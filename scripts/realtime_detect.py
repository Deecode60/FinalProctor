"""
Real-time exam proctoring detector.

Detection layers (in order of confidence):
  1. Rule-based  — immediate flags from calibrated MediaPipe thresholds
  2. ML classifier — per-frame windowed probability from trained GBM (if available)
  3. Phone/book  — YOLOv8 COCO object detection (if ultralytics installed)

Usage:
  python scripts/realtime_detect.py
  python scripts/realtime_detect.py --no-yolo     (skip phone detection)
  python scripts/realtime_detect.py --no-ml       (skip ML classifier)
"""
import argparse
import collections
import datetime
import json
import queue
import re
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import joblib
import mediapipe as mp
import numpy as np
import pandas as pd

from src.features.calibrator import Calibrator
from src.features.rule_detector import RuleDetector
from src.data.perframe_loader import _window_features
from src.utils.config import DEFAULTS

MODEL_PATH = Path(DEFAULTS["results_dir"]) / "perframe_detector.joblib"

# ── Argument parsing ──────────────────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--no-yolo",  action="store_true", help="Disable phone detection")
parser.add_argument("--no-ml",    action="store_true", help="Disable ML classifier")
parser.add_argument("--no-audio", action="store_true", help="Disable audio VAD")
args = parser.parse_args()

# ── MediaPipe setup ───────────────────────────────────────────────────────────
face_mesh = mp.solutions.face_mesh.FaceMesh(
    static_image_mode=False,
    max_num_faces=2,
    refine_landmarks=True,
    min_detection_confidence=0.75,
    min_tracking_confidence=0.5,
)
hands = mp.solutions.hands.Hands(
    static_image_mode=False,
    max_num_hands=2,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
)

# ── YOLOv8 phone detector (optional) ─────────────────────────────────────────
phone_detector = None
if not args.no_yolo:
    try:
        from src.features.phone_detector import PhoneDetector
        phone_detector = PhoneDetector(model_size="s")
    except Exception as e:
        print(f"[YOLO] disabled: {e}")

# ── Audio VAD (optional) ─────────────────────────────────────────────────────
audio_queue    = queue.Queue()
audio_detector = None
if not getattr(args, "no_audio", False):
    try:
        from src.features.audio_detector import AudioDetector
        audio_detector = AudioDetector(audio_queue)
        audio_detector.start()
    except Exception as e:
        print(f"[Audio] disabled: {e}")

# ── ML classifier (optional) ──────────────────────────────────────────────────
ml_bundle    = None
ml_model     = None
ml_threshold = 0.5    # overridden by value saved in model bundle
ml_baseline  = None   # set after calibration

if not args.no_ml and MODEL_PATH.exists():
    try:
        ml_bundle    = joblib.load(MODEL_PATH)
        ml_model     = ml_bundle["model"]
        ml_threshold = ml_bundle.get("threshold", 0.5)
        print(f"[ML] loaded: {MODEL_PATH.name}  threshold={ml_threshold:.2f}")
    except Exception as e:
        print(f"[ML] failed to load: {e}")
elif not args.no_ml:
    print(f"[ML] model not found at {MODEL_PATH} — run train_loso.py first")


# ── Feature extraction from a single frame ───────────────────────────────────

def extract_mediapipe_features(frame_rgb: np.ndarray) -> dict:
    """Extract raw per-frame features (same as realtime_detect original)."""
    h, w = frame_rgb.shape[:2]

    face_result = face_mesh.process(frame_rgb)
    hand_result = hands.process(frame_rgb)

    feat = {
        "face_count":     0,
        "head_yaw":       None,
        "head_pitch":     None,
        "head_roll":      None,
        "gaze_dx":        None,
        "gaze_dy":        None,
        "hand_near_face": False,
        "too_close":      False,
        "face_bbox":      None,   # (x1, y1, x2, y2) pixels — used to filter phone FP
        "hand_bboxes":    [],     # list of (x1, y1, x2, y2) per detected hand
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
        feat["face_bbox"] = (float(min(xs)), float(min(ys)),
                             float(max(xs)), float(max(ys)))

        # Face fills >55% of frame width — person is too close, measurements unreliable
        feat["too_close"] = (face_w / w) > 0.55

        left_eye_x  = lm[33].x * w;  left_eye_y  = lm[33].y * h
        right_eye_x = lm[263].x * w; right_eye_y = lm[263].y * h
        nose_tip_x  = lm[1].x * w;   nose_tip_y  = lm[1].y * h

        feat["head_roll"]  = float(np.degrees(np.arctan2(
            right_eye_y - left_eye_y, right_eye_x - left_eye_x)))

        # Normalize by face dimensions → distance-invariant ratios (~0.0–0.3 range).
        # Without normalization, leaning closer triples pixel values and falsely triggers
        # the calibrated sigma thresholds.
        if face_w > 1 and face_h > 1:
            feat["head_yaw"]   = float((nose_tip_x - (left_eye_x + right_eye_x) / 2) / face_w)
            feat["head_pitch"] = float((nose_tip_y - (left_eye_y + right_eye_y) / 2) / face_h)

        if len(lm) > 477:
            # Iris position within eye socket — head-pose-independent gaze ratio.
            # ~0.5 = looking straight, deviates toward 0 or 1 when looking sideways.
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
            hxs = [l.x * w for l in hand_lm.landmark]
            hys = [l.y * h for l in hand_lm.landmark]
            feat["hand_bboxes"].append((float(min(hxs)), float(min(hys)),
                                        float(max(hxs)), float(max(hys))))
            wrist_y = hand_lm.landmark[0].y * h
            if face_y < wrist_y < face_y + face_h:
                feat["hand_near_face"] = True

    return feat


def features_to_df_row(feat: dict) -> dict:
    """Convert raw feature dict to a row compatible with perframe_loader."""
    return {
        "face_present":  int(feat["face_count"] > 0),
        "face_count":    feat["face_count"],
        "head_yaw":      feat["head_yaw"]   or 0.0,
        "head_pitch":    feat["head_pitch"] or 0.0,
        "head_roll":     feat["head_roll"]  or 0.0,
        "gaze_dx":       feat["gaze_dx"]    or 0.0,
        "gaze_dy":       feat["gaze_dy"]    or 0.0,
        "hand_near_face": int(feat["hand_near_face"]),
    }


# ── Drawing helpers ───────────────────────────────────────────────────────────

def draw_overlay(frame, status: str, flags: list, color: tuple,
                 ml_prob: float = None, phone_info: dict = None,
                 progress: float = None, elapsed_session: float = None,
                 flag_total: int = None):
    h, w = frame.shape[:2]

    # Top bar
    cv2.rectangle(frame, (0, 0), (w, 100), (0, 0, 0), -1)
    cv2.putText(frame, f"Status: {status}", (15, 38),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, color, 2)

    # Session timer + flag count (top-right, second line)
    if elapsed_session is not None:
        mins, secs = divmod(int(elapsed_session), 60)
        cv2.putText(frame, f"Session {mins:02d}:{secs:02d}  Flags: {flag_total}",
                    (w - 320, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)

    # ML risk meter — green < 40%, amber 40-70%, red > 70%
    if ml_prob is not None:
        if ml_prob < 0.40:
            ml_color = (0, 200, 0)
        elif ml_prob < 0.70:
            ml_color = (0, 165, 255)   # orange
        else:
            ml_color = (0, 0, 255)
        cv2.putText(frame, f"ML risk: {ml_prob:.0%}", (15, 68),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, ml_color, 2)

    # Object detection alert (top-right corner)
    if phone_info:
        alert = []
        if phone_info.get("phone_detected"):
            alert.append(f"PHONE {phone_info['phone_confidence']:.0%}")
        if phone_info.get("book_detected"):
            alert.append(f"BOOK {phone_info['book_confidence']:.0%}")
        if phone_info.get("laptop_detected"):
            alert.append(f"LAPTOP {phone_info['laptop_confidence']:.0%}")
        if alert:
            cv2.putText(frame, "  ".join(alert), (w - 320, 38),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 255), 2)

    # Calibration progress
    if progress is not None:
        bar_w = int((w - 30) * progress)
        cv2.rectangle(frame, (15, 78), (w - 15, 93), (50, 50, 50), -1)
        cv2.rectangle(frame, (15, 78), (15 + bar_w, 93), (0, 200, 0), -1)

    # Rule-based flags
    for i, flag in enumerate(flags):
        cv2.putText(frame, f"! {flag}", (15, h - 15 - i * 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)


# ── Main loop ─────────────────────────────────────────────────────────────────

CALIBRATION_DURATION = 10   # seconds
FRAME_BUFFER_SIZE    = 5    # seconds of frames for ML windowing
EVENT_COOLDOWN       = 8.0  # seconds before re-logging the same flag type

EVIDENCE_DIR  = Path(DEFAULTS["results_dir"]) / "session_evidence"
SESSION_ID    = datetime.datetime.now().strftime("session_%Y%m%d_%H%M%S")
SESSION_DIR   = EVIDENCE_DIR / SESSION_ID
SNAPSHOT_DIR  = SESSION_DIR / "snapshots"
CLIP_DIR      = SESSION_DIR / "clips"
AUDIO_DIR     = SESSION_DIR / "audio"

# Evidence clip settings
# Clips are saved only for ambiguous rule-based flags — the ones a single snapshot
# cannot prove or disprove (head turn, gaze, hand near face).
# High-confidence object detections (phone, second face) get snapshots only —
# the image alone is self-evident.
CLIP_RULE_TYPES = {"Head turned away", "Gaze off screen", "Hand near face"}
CLIP_PRE_SECS   = 5    # seconds of footage before the flag fires (from rolling buffer)
CLIP_POST_SECS  = 3    # seconds recorded after the flag fires
CLIP_SUBSAMPLE  = 3    # store every 3rd frame → ~10 fps effective at 30 fps camera
CLIP_FPS        = 10   # playback fps written to file

cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("ERROR: Cannot open webcam")
    sys.exit(1)

calibrator        = Calibrator(duration=CALIBRATION_DURATION)
rule_detector     = None
calibrated        = False
calibration_start = time.time()

# Rolling buffer for ML windowing — stores last 5 feature rows
feature_buffer = collections.deque(maxlen=FRAME_BUFFER_SIZE)

YOLO_INTERVAL = 5   # Run YOLO every N frames — phones don't move every frame

# Session evidence — mirrors the PRD's EventLog / FlaggedEvent data model
session_start_time    = None
session_events        = []   # [{time, type, confidence, snapshot, clip, audio_clip}, ...]
last_event_time       = {}   # flag_type -> last logged timestamp
pending_audio_events  = {}   # trigger_time -> event dict; filled on audio_ready

# Rolling raw-frame buffer for clip evidence (populated every CLIP_SUBSAMPLE frames)
_clip_buffer_size = int(30 / CLIP_SUBSAMPLE * CLIP_PRE_SECS)  # ~50 frames
clip_frame_buffer = collections.deque(maxlen=_clip_buffer_size)

# Active post-event recordings: rec_key -> {pre_frames, post_frames, end_time, ...}
active_recordings: dict = {}

def _write_clip(rec: dict):
    """Write pre+post frames to an MP4 (fallback AVI) and update the event dict."""
    all_frames = rec["pre_frames"] + rec["post_frames"]
    if not all_frames:
        return
    h, w = all_frames[0].shape[:2]
    CLIP_DIR.mkdir(parents=True, exist_ok=True)
    stem = f"{rec['ts_str']}_{rec['safe_name']}"

    path = CLIP_DIR / f"{stem}.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), CLIP_FPS, (w, h))
    if not writer.isOpened():
        path = CLIP_DIR / f"{stem}.avi"
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), CLIP_FPS, (w, h))

    for fr in all_frames:
        writer.write(fr)
    writer.release()

    rel = str(path.relative_to(Path(DEFAULTS["results_dir"]))).replace("\\", "/")
    rec["event_ref"]["clip"] = rel


def _save_wav(frames: list, sample_rate: int, path: Path):
    """Write raw PCM frames (16-bit mono) to a WAV file."""
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)   # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(b"".join(frames))


def _overlap_fraction(a, b) -> float:
    """Fraction of box a's area covered by box b (0.0–1.0)."""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1 = max(ax1, bx1); iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2); iy2 = min(ay2, by2)
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    area_a = (ax2 - ax1) * (ay2 - ay1)
    return ((ix2 - ix1) * (iy2 - iy1)) / area_a if area_a > 0 else 0.0


def _filter_phone_boxes(phone_info: dict, face_bbox, hand_bboxes: list,
                         frame_h: int = 480, frame_w: int = 640) -> dict:
    """
    Remove YOLO phone/object detections that are body parts or too small to be real.

    Three guards applied in order:

    1. Minimum size — a detectable phone must cover ≥0.8% of the frame area.
       Earphones/earbuds produce tiny (~20×25 px) boxes; real phones are
       80×150 px or larger. This single check eliminates nearly all earbud FPs.

    2. Expanded face overlap — if the box overlaps >40% with the face region
       (padded 25% on each side to include the ears), it is the user's own
       body near the camera, not a phone.

    3. Hand overlap — if the box overlaps >30% with any MediaPipe hand it is
       the hand being mis-classified, not a phone.
    """
    if not phone_info or not phone_info.get("boxes"):
        return phone_info

    # Pre-compute expanded face bbox (ears sit just outside the raw face mesh)
    expanded_face = None
    if face_bbox:
        fx1, fy1, fx2, fy2 = face_bbox
        pad_x = (fx2 - fx1) * 0.25
        pad_y = (fy2 - fy1) * 0.25
        expanded_face = (fx1 - pad_x, fy1 - pad_y, fx2 + pad_x, fy2 + pad_y)

    min_area = frame_h * frame_w * 0.008   # 0.8% of frame — earphone ≪ this

    kept = []
    for box in phone_info["boxes"]:
        x1, y1, x2, y2 = box[3], box[4], box[5], box[6]
        det = (x1, y1, x2, y2)

        # Guard 1 — too small to be a real phone
        if (x2 - x1) * (y2 - y1) < min_area:
            continue

        # Guard 2 — overlaps with (expanded) face → arm/shoulder/ear region
        if expanded_face and _overlap_fraction(det, expanded_face) > 0.40:
            continue

        # Guard 3 — overlaps with detected hand → hand mis-classified as phone
        if any(_overlap_fraction(det, hb) > 0.30 for hb in hand_bboxes):
            continue

        kept.append(box)

    result = {
        "phone_detected":  False, "phone_confidence":  0.0,
        "book_detected":   False, "book_confidence":   0.0,
        "laptop_detected": False, "laptop_confidence": 0.0,
        "boxes": kept,
    }
    for box in kept:
        cls_id, conf = box[0], box[2]
        if cls_id == 67 and conf > result["phone_confidence"]:
            result["phone_confidence"] = conf; result["phone_detected"] = True
        elif cls_id == 73 and conf > result["book_confidence"]:
            result["book_confidence"] = conf; result["book_detected"] = True
        elif cls_id == 63 and conf > result["laptop_confidence"]:
            result["laptop_confidence"] = conf; result["laptop_detected"] = True
    return result


print("Starting — sit normally and look at the screen for calibration.")

frame_count = 0
phone_info  = None   # cache last YOLO result between YOLO_INTERVAL frames

while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    raw_feat  = extract_mediapipe_features(frame_rgb)
    elapsed   = time.time() - calibration_start
    frame_count += 1

    # Low-light guard: iris landmark accuracy degrades sharply in poor lighting.
    # Suppress gaze features so the calibrated sigma threshold doesn't fire on
    # meaningless iris drift. calibrator.is_deviation() already returns False for None.
    if np.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)) < 60:
        raw_feat["gaze_dx"] = None
        raw_feat["gaze_dy"] = None

    # Buffer for ML windowing
    feature_buffer.append(features_to_df_row(raw_feat))

    # Rolling raw-frame buffer — keep last CLIP_PRE_SECS seconds for clip pre-event footage
    if frame_count % CLIP_SUBSAMPLE == 0:
        clip_frame_buffer.append(frame.copy())

    # Advance active post-event recordings; flush any that have reached their end time
    _now = time.time()
    _done = [k for k, r in active_recordings.items() if _now >= r["end_time"]]
    for k in _done:
        _write_clip(active_recordings.pop(k))
    for rec in active_recordings.values():
        if frame_count % CLIP_SUBSAMPLE == 0:
            rec["post_frames"].append(frame.copy())

    # Phone detection — throttled to every YOLO_INTERVAL frames
    if phone_detector is not None and frame_count % YOLO_INTERVAL == 0:
        phone_info = phone_detector.detect(frame)
        # Suppress detections that overlap with the user's own face or hands.
        # The COCO model regularly fires on raised forearms and chin/neck regions.
        fh, fw = frame.shape[:2]
        phone_info = _filter_phone_boxes(
            phone_info,
            raw_feat.get("face_bbox"),
            raw_feat.get("hand_bboxes", []),
            frame_h=fh, frame_w=fw,
        )
    if phone_detector is not None and phone_info is not None:
        frame = phone_detector.draw_boxes(frame, phone_info)

    # ── Calibration phase ─────────────────────────────────────────────────
    if not calibrated:
        progress  = min(elapsed / CALIBRATION_DURATION, 1.0)
        remaining = max(0, CALIBRATION_DURATION - int(elapsed))

        if raw_feat["head_yaw"] is not None:
            calibrator.collect(raw_feat)

        draw_overlay(
            frame,
            status=f"Calibrating... {remaining}s",
            flags=["Sit normally and look at the screen"],
            color=(0, 200, 255),
            progress=progress,
        )

        if elapsed >= CALIBRATION_DURATION:
            calibrator.compute_baseline()
            rule_detector = RuleDetector(calibrator)

            # Set ML baseline from calibration non-cheat frames
            if ml_model is not None:
                baseline_rows = [features_to_df_row(s) for s in calibrator._samples]
                if baseline_rows:
                    bl_df      = pd.DataFrame(baseline_rows)
                    bl_window  = _window_features(bl_df)
                    ml_baseline = bl_window
                    print("[ML] baseline computed from calibration data")

            calibrated = True
            session_start_time = time.time()
            print("Calibration complete. Monitoring...")

    # ── Detection phase ───────────────────────────────────────────────────
    elif raw_feat.get("too_close", False):
        h_f, w_f = frame.shape[:2]
        cv2.rectangle(frame, (0, 0), (w_f, 80), (0, 140, 255), -1)
        cv2.putText(frame, "Move back from camera", (15, 52),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 2)

    else:
        # ── Drain audio event queue ───────────────────────────────────────
        while not audio_queue.empty():
            try:
                msg = audio_queue.get_nowait()
            except queue.Empty:
                break

            if msg["type"] == "voice_detected":
                t_trigger = msg["trigger_time"]
                if t_trigger - last_event_time.get("Voice activity", -1e9) >= EVENT_COOLDOWN:
                    last_event_time["Voice activity"] = t_trigger
                    evt = {
                        "time_seconds": round(t_trigger - session_start_time, 1),
                        "type":         "Voice activity",
                        "confidence":   None,
                        "snapshot":     None,        # audio evidence needs no visual proof
                        "clip":         None,
                        "audio_clip":   None,        # filled when audio_ready arrives
                    }
                    session_events.append(evt)
                    pending_audio_events[t_trigger] = evt

            elif msg["type"] == "audio_ready":
                evt_ref = pending_audio_events.pop(msg["trigger_time"], None)
                if evt_ref is not None:
                    ts_str   = datetime.datetime.fromtimestamp(
                        msg["trigger_time"]).strftime("%H%M%S")
                    wav_path = AUDIO_DIR / f"{ts_str}_Voice_activity.wav"
                    _save_wav(msg["frames"], msg["sample_rate"], wav_path)
                    rel = str(wav_path.relative_to(
                        Path(DEFAULTS["results_dir"]))).replace("\\", "/")
                    evt_ref["audio_clip"] = rel

        rule_result = rule_detector.detect(raw_feat)
        flags       = list(rule_result.flags)

        # ML classifier — informational risk score only, does NOT trigger SUSPICIOUS
        ml_prob = None
        if ml_model is not None and ml_baseline is not None and len(feature_buffer) >= 2:
            try:
                buf_df   = pd.DataFrame(list(feature_buffer))
                window_v = _window_features(buf_df)
                delta    = window_v - ml_baseline
                ml_prob  = float(ml_model.predict_proba(delta.reshape(1, -1))[0][1])
            except Exception:
                pass

        # Object detection flags
        object_detected = False
        if phone_info:
            if phone_info["phone_detected"]:
                flags.append(f"Phone in frame ({phone_info['phone_confidence']:.0%})")
                object_detected = True
            if phone_info["book_detected"]:
                flags.append(f"Book/notes in frame ({phone_info['book_confidence']:.0%})")
                object_detected = True
            if phone_info.get("laptop_detected"):
                flags.append(f"Laptop in frame ({phone_info['laptop_confidence']:.0%})")
                object_detected = True

        is_suspicious = rule_result.is_cheating or object_detected

        if is_suspicious:
            status = "SUSPICIOUS"
            color  = (0, 0, 255)
        else:
            status = "NORMAL"
            color  = (0, 200, 0)

        elapsed_session = time.time() - session_start_time
        draw_overlay(frame, status=status, flags=flags, color=color,
                     ml_prob=ml_prob, phone_info=phone_info,
                     elapsed_session=elapsed_session, flag_total=len(session_events))

        # ── Log new sustained flags as session events + evidence ─────────────
        now = time.time()
        for raw_flag in flags:
            m = re.match(r"^(.*?)(?:\s*\(([\d.]+)%\))?$", raw_flag)
            flag_type = m.group(1).strip() if m else raw_flag
            conf      = float(m.group(2)) / 100 if (m and m.group(2)) else None

            if now - last_event_time.get(flag_type, -1e9) >= EVENT_COOLDOWN:
                last_event_time[flag_type] = now
                ts_str    = datetime.datetime.now().strftime("%H%M%S")
                safe_name = re.sub(r"[^\w]+", "_", flag_type).strip("_")

                # Snapshot — every flag type
                SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
                snap_path = SNAPSHOT_DIR / f"{ts_str}_{safe_name}.jpg"
                cv2.imwrite(str(snap_path), frame)
                snap_rel  = str(snap_path.relative_to(
                    Path(DEFAULTS["results_dir"]))).replace("\\", "/")

                event = {
                    "time_seconds": round(now - session_start_time, 1),
                    "type":         flag_type,
                    "confidence":   conf,
                    "snapshot":     snap_rel,
                    "clip":         None,
                }
                session_events.append(event)

                # Clip — ambiguous rule-based flags only (head, gaze, hand)
                # High-confidence object detections need no clip; the snapshot is
                # self-evident (phone visible, two faces visible).
                if flag_type in CLIP_RULE_TYPES:
                    rec_key = f"{ts_str}_{safe_name}"
                    active_recordings[rec_key] = {
                        "pre_frames": list(clip_frame_buffer),
                        "post_frames": [],
                        "end_time":   now + CLIP_POST_SECS,
                        "safe_name":  safe_name,
                        "ts_str":     ts_str,
                        "event_ref":  event,
                    }

    cv2.imshow("Exam Proctoring System", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
face_mesh.close()
hands.close()
cv2.destroyAllWindows()

if audio_detector is not None:
    audio_detector.stop()

# Flush any clip recordings that were still in their post-event window when the user quit
for rec in active_recordings.values():
    _write_clip(rec)
active_recordings.clear()

# Flush any pending audio clips whose post-event window hadn't finished
while not audio_queue.empty():
    try:
        msg = audio_queue.get_nowait()
        if msg["type"] == "audio_ready":
            evt_ref = pending_audio_events.pop(msg["trigger_time"], None)
            if evt_ref is not None:
                ts_str   = datetime.datetime.fromtimestamp(
                    msg["trigger_time"]).strftime("%H%M%S")
                wav_path = AUDIO_DIR / f"{ts_str}_Voice_activity.wav"
                _save_wav(msg["frames"], msg["sample_rate"], wav_path)
                rel = str(wav_path.relative_to(
                    Path(DEFAULTS["results_dir"]))).replace("\\", "/")
                evt_ref["audio_clip"] = rel
    except queue.Empty:
        break

# ── Session summary — mirrors PRD's ProctoringSession.risk_score (FR-50) ────
if session_start_time is not None:
    duration = time.time() - session_start_time
    total_flags = len(session_events)

    flag_counts = {}
    confirmed_types = {"Multiple faces detected", "Phone in frame", "Book/notes in frame", "Laptop in frame"}
    confirmed_flags = 0
    for e in session_events:
        flag_counts[e["type"]] = flag_counts.get(e["type"], 0) + 1
        if e["type"] in confirmed_types:
            confirmed_flags += 1

    # PRD FR-50: Low 0-2, Medium 3-5 or 1 confirmed, High 6+ or 2+ confirmed
    if total_flags >= 6 or confirmed_flags >= 2:
        risk = "HIGH"
    elif total_flags >= 3 or confirmed_flags >= 1:
        risk = "MEDIUM"
    else:
        risk = "LOW"

    print("\n" + "=" * 50)
    print("SESSION SUMMARY")
    print("=" * 50)
    print(f"Duration:       {duration / 60:.1f} minutes")
    print(f"Total flags:    {total_flags}")
    print(f"Risk score:     {risk}")
    if flag_counts:
        print("\nBreakdown:")
        for ftype, count in sorted(flag_counts.items(), key=lambda x: -x[1]):
            print(f"  {ftype}: {count}")
    print(f"\nSession folder: {SESSION_DIR}")
    print(f"  snapshots/   {SNAPSHOT_DIR.exists() and len(list(SNAPSHOT_DIR.glob('*'))) or 0} files")
    print(f"  clips/       {CLIP_DIR.exists() and len(list(CLIP_DIR.glob('*'))) or 0} files")
    print(f"  audio/       {AUDIO_DIR.exists() and len(list(AUDIO_DIR.glob('*'))) or 0} files")

    report = {
        "session_id":       SESSION_ID,
        "duration_seconds": round(duration, 1),
        "total_flags":      total_flags,
        "confirmed_flags":  confirmed_flags,
        "risk_score":       risk,
        "flag_breakdown":   flag_counts,
        "events":           session_events,
    }
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    report_path = SESSION_DIR / "session_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"Full session report: {report_path}")
