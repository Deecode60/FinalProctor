"""
Extract per-second MediaPipe features from all OEP webcam videos.

Features are computed with the same normalization used at inference time in
realtime_detect.py — face-size-normalized head pose and iris-within-socket gaze
ratios — so the trained GBM operates on the same scale in both training and inference.

Saves to: untracked/oep-dataset/label_visualizations/oep_perframe_features.csv

Runtime: ~1.5-2 hours on CPU.
Checkpoints per subject so it can be safely interrupted and resumed.

NOTE: If you change this feature computation, delete the perframe_checkpoints/
directory before re-running so all subjects are re-extracted with the new logic.
"""
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import mediapipe as mp
import numpy as np
import pandas as pd

from src.utils.config import DEFAULTS

# Only visual cheating types — exclude Type 5 (audio, no visual signal)
VISUAL_CHEAT_TYPES = {1, 2, 3, 6}

OEP_ROOT       = DEFAULTS["video_root"]
OUTPUT_DIR     = OEP_ROOT.parent / "label_visualizations"
OUTPUT_CSV     = OUTPUT_DIR / "oep_perframe_features.csv"
CHECKPOINT_DIR = OUTPUT_DIR / "perframe_checkpoints"

SAMPLE_FPS = 1.0  # Extract one frame per second

# ── MediaPipe — static_image_mode=True for offline frame-by-frame processing ──
_face_mesh = mp.solutions.face_mesh.FaceMesh(
    static_image_mode=True,
    max_num_faces=2,
    refine_landmarks=True,
    min_detection_confidence=0.75,
)
_hands = mp.solutions.hands.Hands(
    static_image_mode=True,
    max_num_hands=2,
    min_detection_confidence=0.5,
)


def extract_normalized_features(frame_bgr: np.ndarray) -> dict:
    """
    Extract per-frame features using the same normalization as realtime_detect.py.

    Head pose: normalized by face bounding-box size → distance-invariant ratios.
    Gaze:      iris position within the eye socket → pose-independent ratio (~0.5 = centre).

    This must stay in sync with extract_mediapipe_features() in realtime_detect.py.
    """
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    h, w = frame_rgb.shape[:2]

    face_result = _face_mesh.process(frame_rgb)
    hand_result = _hands.process(frame_rgb)

    feat = {
        "face_count":     0,
        "head_yaw":       0.0,
        "head_pitch":     0.0,
        "head_roll":      0.0,
        "gaze_dx":        0.0,
        "gaze_dy":        0.0,
        "hand_near_face": 0,
    }

    face_y = face_h = 0.0

    if face_result.multi_face_landmarks:
        feat["face_count"] = len(face_result.multi_face_landmarks)
        lm = face_result.multi_face_landmarks[0].landmark

        xs = [l.x * w for l in lm]
        ys = [l.y * h for l in lm]
        face_y = float(min(ys))
        face_h = float(max(ys) - min(ys))
        face_w = float(max(xs) - min(xs))

        left_eye_x  = lm[33].x * w;  left_eye_y  = lm[33].y * h
        right_eye_x = lm[263].x * w; right_eye_y = lm[263].y * h
        nose_tip_x  = lm[1].x * w;   nose_tip_y  = lm[1].y * h

        feat["head_roll"] = float(np.degrees(np.arctan2(
            right_eye_y - left_eye_y, right_eye_x - left_eye_x)))

        if face_w > 1 and face_h > 1:
            feat["head_yaw"]   = float((nose_tip_x - (left_eye_x + right_eye_x) / 2) / face_w)
            feat["head_pitch"] = float((nose_tip_y - (left_eye_y + right_eye_y) / 2) / face_h)

        if len(lm) > 477:
            l_w = abs(lm[33].x  - lm[133].x)
            r_w = abs(lm[263].x - lm[362].x)
            gr_l = (lm[468].x - min(lm[33].x, lm[133].x)) / l_w if l_w > 0.001 else 0.5
            gr_r = (lm[473].x - min(lm[263].x, lm[362].x)) / r_w if r_w > 0.001 else 0.5

            l_h = abs(lm[159].y - lm[145].y)
            r_h = abs(lm[386].y - lm[374].y)
            gv_l = (lm[468].y - min(lm[159].y, lm[145].y)) / l_h if l_h > 0.001 else 0.5
            gv_r = (lm[473].y - min(lm[386].y, lm[374].y)) / r_h if r_h > 0.001 else 0.5

            feat["gaze_dx"] = float((gr_l + gr_r) / 2)
            feat["gaze_dy"] = float((gv_l + gv_r) / 2)

    if hand_result.multi_hand_landmarks and feat["face_count"] > 0:
        for hand_lm in hand_result.multi_hand_landmarks:
            wrist_y = hand_lm.landmark[0].y * h
            if face_y < wrist_y < face_y + face_h:
                feat["hand_near_face"] = 1

    return feat


def parse_gt(gt_path: Path):
    events = []
    with open(gt_path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 3:
                continue
            try:
                start = int(parts[0])
                end   = int(parts[1].strip())
                ctype = int(parts[2])
                events.append((start, end, ctype))
            except ValueError:
                continue
    return events


def get_label(timestamp_sec: float, events):
    for start, end, ctype in events:
        if start <= timestamp_sec <= end:
            if ctype in VISUAL_CHEAT_TYPES:
                return "cheat", ctype
            return "non-cheat", 0
    return "non-cheat", 0


def find_webcam_video(subject_dir: Path):
    for f in subject_dir.glob("*.avi"):
        if f.stem[-1] == "1":
            return f
    avis = list(subject_dir.glob("*.avi"))
    return avis[0] if avis else None


def extract_subject(subject_dir: Path):
    gt_path = subject_dir / "gt.txt"
    if not gt_path.exists():
        print(f"  [skip] no gt.txt")
        return []

    video_path = find_webcam_video(subject_dir)
    if video_path is None:
        print(f"  [skip] no webcam video")
        return []

    events = parse_gt(gt_path)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"  [skip] cannot open video")
        return []

    video_fps    = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_sec = total_frames / video_fps if video_fps > 0 else 0
    frame_step   = max(1, int(round(video_fps / SAMPLE_FPS)))

    print(f"  {video_path.name}: {duration_sec:.0f}s @ {video_fps:.1f}fps -> "
          f"~{int(duration_sec * SAMPLE_FPS)} samples")

    rows = []
    frame_idx = 0
    last_print = time.time()

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % frame_step == 0:
            timestamp_sec = frame_idx / video_fps
            label, cheat_type = get_label(timestamp_sec, events)

            feat = extract_normalized_features(frame)

            rows.append({
                "subject":        subject_dir.name,
                "timestamp":      round(timestamp_sec, 2),
                "label":          label,
                "cheat_type":     cheat_type,
                "face_present":   int(feat["face_count"] > 0),
                "face_count":     feat["face_count"],
                "head_yaw":       feat["head_yaw"],
                "head_pitch":     feat["head_pitch"],
                "head_roll":      feat["head_roll"],
                "gaze_dx":        feat["gaze_dx"],
                "gaze_dy":        feat["gaze_dy"],
                "hand_near_face": feat["hand_near_face"],
            })

            if time.time() - last_print >= 60:
                pct = (frame_idx / total_frames * 100) if total_frames > 0 else 0
                print(f"    {pct:.0f}% - {len(rows)} frames extracted")
                last_print = time.time()

        frame_idx += 1

    cap.release()
    return rows


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)

    subject_dirs = sorted(OEP_ROOT.glob("subject*"))
    print(f"OEP root:    {OEP_ROOT}")
    print(f"Subjects:    {len(subject_dirs)}")
    print(f"Output CSV:  {OUTPUT_CSV}")
    print(f"Sample rate: {SAMPLE_FPS} fps")
    print()

    all_dfs    = []
    total_rows = 0
    run_start  = time.time()

    for i, subject_dir in enumerate(subject_dirs, 1):
        checkpoint = CHECKPOINT_DIR / f"{subject_dir.name}.csv"
        print(f"[{i:02d}/{len(subject_dirs)}] {subject_dir.name}", end="")

        if checkpoint.exists():
            df_s = pd.read_csv(checkpoint)
            all_dfs.append(df_s)
            total_rows += len(df_s)
            cheat_n = (df_s["label"] == "cheat").sum()
            print(f" - checkpoint ({len(df_s)} frames, {cheat_n} cheat)")
            continue

        print()
        t0   = time.time()
        rows = extract_subject(subject_dir)
        dt   = time.time() - t0

        if rows:
            df_s = pd.DataFrame(rows)
            df_s.to_csv(checkpoint, index=False)
            all_dfs.append(df_s)
            total_rows += len(df_s)
            cheat_n = (df_s["label"] == "cheat").sum()
            print(f"  -> {len(rows)} frames | cheat={cheat_n} | {dt:.0f}s")
        else:
            print(f"  -> no data")

    _face_mesh.close()
    _hands.close()

    if all_dfs:
        df_all = pd.concat(all_dfs, ignore_index=True)
        df_all.to_csv(OUTPUT_CSV, index=False)
        elapsed = time.time() - run_start
        print()
        print("=" * 50)
        print(f"Done. {len(df_all)} total frames saved to:")
        print(f"  {OUTPUT_CSV}")
        print(f"Cheat:     {(df_all['label'] == 'cheat').sum()}")
        print(f"Non-cheat: {(df_all['label'] == 'non-cheat').sum()}")
        print(f"Subjects:  {df_all['subject'].nunique()}")
        print(f"Elapsed:   {elapsed/60:.1f} min")
    else:
        print("No data extracted.")


if __name__ == "__main__":
    main()
