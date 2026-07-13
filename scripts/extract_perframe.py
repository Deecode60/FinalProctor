"""
Extract per-second MediaPipe features from all OEP webcam videos.

Saves to: untracked/oep-dataset/label_visualizations/oep_perframe_features.csv

Runtime: ~1.5-2 hours on CPU.
Checkpoints per subject so it can be safely interrupted and resumed.
"""
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import numpy as np
import pandas as pd

from src.features.visual import VisualFeatureExtractor
from src.utils.config import DEFAULTS

# Only visual cheating types - exclude Type 5 (audio, no visual signal)
VISUAL_CHEAT_TYPES = {1, 2, 3, 6}

OEP_ROOT       = DEFAULTS["video_root"]
OUTPUT_DIR     = OEP_ROOT.parent / "label_visualizations"
OUTPUT_CSV     = OUTPUT_DIR / "oep_perframe_features.csv"
CHECKPOINT_DIR = OUTPUT_DIR / "perframe_checkpoints"

SAMPLE_FPS = 1.0  # Extract one frame per second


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
            return "non-cheat", 0  # audio/other cheating = not visual cheat
    return "non-cheat", 0


def find_webcam_video(subject_dir: Path):
    # Webcam video ends with "1" (e.g. Yousef1.avi)
    for f in subject_dir.glob("*.avi"):
        if f.stem[-1] == "1":
            return f
    avis = list(subject_dir.glob("*.avi"))
    return avis[0] if avis else None


def extract_subject(subject_dir: Path, extractor: VisualFeatureExtractor):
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

            feat = extractor.extract_from_frame(frame)

            rows.append({
                "subject":       subject_dir.name,
                "timestamp":     round(timestamp_sec, 2),
                "label":         label,
                "cheat_type":    cheat_type,
                "face_present":  int(feat["face_count"] > 0),
                "face_count":    feat["face_count"],
                "head_yaw":      feat["head_yaw"]   if feat["head_yaw"]   is not None else 0.0,
                "head_pitch":    feat["head_pitch"] if feat["head_pitch"] is not None else 0.0,
                "head_roll":     feat["head_roll"]  if feat["head_roll"]  is not None else 0.0,
                "gaze_dx":       feat["gaze_dx"]    if feat["gaze_dx"]    is not None else 0.0,
                "gaze_dy":       feat["gaze_dy"]    if feat["gaze_dy"]    is not None else 0.0,
                "hand_near_face": int(feat["hand_near_face"]),
            })

            # Progress print every 60 seconds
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

    extractor  = VisualFeatureExtractor()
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
        rows = extract_subject(subject_dir, extractor)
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

    extractor.close()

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
