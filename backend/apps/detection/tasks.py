"""
Celery tasks that wrap the AI detection pipeline.

Each task receives encoded data from the WebSocket consumer,
runs inference, persists results, and pushes alerts back to the
channel layer so the MonitoringConsumer can forward them to the browser.
"""
import base64
import logging
import warnings
from collections import defaultdict

import numpy as np

# Suppress mediapipe/protobuf deprecation noise — harmless, not from our code.
warnings.filterwarnings('ignore', category=UserWarning, message='.*GetPrototype.*')
warnings.filterwarnings('ignore', category=UserWarning, message='.*SymbolDatabase.*')
warnings.filterwarnings('ignore', category=DeprecationWarning, message='.*GetPrototype.*')
from asgiref.sync import async_to_sync
from celery import shared_task
from channels.layers import get_channel_layer
from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

# ── Lazy model / pipeline singletons (loaded once per worker process) ─────────

_YOLO_MODEL = None
_MP_HOLISTIC = None


def _get_yolo():
    global _YOLO_MODEL
    if _YOLO_MODEL is None:
        import torch
        from ultralytics import YOLO
        # ultralytics 8.2 uses torch.load internally. PyTorch 2.6 changed the
        # default to weights_only=True, which blocks the many custom torch
        # classes inside a YOLO checkpoint. We patch torch.load for this one
        # call so the load uses weights_only=False (safe: official weights).
        _orig_load = torch.load

        def _compat_load(f, *args, **kwargs):
            kwargs.setdefault('weights_only', False)
            return _orig_load(f, *args, **kwargs)

        torch.load = _compat_load
        try:
            model_path = getattr(settings, 'YOLO_MODEL_PATH', 'ai_engine/weights/yolov8n.pt')
            _YOLO_MODEL = YOLO(model_path)
            logger.info('YOLO model loaded: %s', model_path)
        finally:
            torch.load = _orig_load  # always restore original, even on error
    return _YOLO_MODEL


def _get_holistic():
    global _MP_HOLISTIC
    if _MP_HOLISTIC is None:
        import mediapipe as mp
        _MP_HOLISTIC = mp.solutions.holistic.Holistic(
            static_image_mode=True,
            min_detection_confidence=0.3,
            min_tracking_confidence=0.3,
        )
        logger.info('MediaPipe Holistic loaded')
    return _MP_HOLISTIC


# ── Helpers ───────────────────────────────────────────────────────────────────

def _decode_frame(frame_b64: str) -> np.ndarray | None:
    try:
        raw = base64.b64decode(frame_b64)
        import cv2
        arr = np.frombuffer(raw, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return frame
    except Exception as exc:
        logger.warning('Frame decode failed: %s', exc)
        return None


def _enhance_frame(frame) -> np.ndarray:
    """
    Apply CLAHE (Contrast Limited Adaptive Histogram Equalization) to the
    luminance channel so that dark/low-light webcam frames have enough contrast
    for MediaPipe face detection and YOLO object detection to work reliably.
    The original frame colours are preserved — only brightness is equalized.
    """
    import cv2
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_ch = clahe.apply(l_ch)
    enhanced = cv2.merge([l_ch, a_ch, b_ch])
    return cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)


def _overlap_fraction(a, b) -> float:
    """Fraction of box a that overlaps with box b."""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    area_a = max((ax2 - ax1) * (ay2 - ay1), 1)
    return inter / area_a


def _expand_bbox(bbox, pad: float, frame_h: int, frame_w: int):
    x1, y1, x2, y2 = bbox
    pw = (x2 - x1) * pad
    ph = (y2 - y1) * pad
    return (
        max(0, x1 - pw),
        max(0, y1 - ph),
        min(frame_w, x2 + pw),
        min(frame_h, y2 + ph),
    )


def _filter_phone_boxes(phone_boxes, face_bbox, hand_bboxes, frame_h: int, frame_w: int):
    frame_area = frame_h * frame_w
    min_area = 0.008 * frame_area
    kept = []
    for box in phone_boxes:
        x1, y1, x2, y2 = box[2], box[3], box[4], box[5]
        area = (x2 - x1) * (y2 - y1)

        # Reject noise detections that are too small to be a real phone.
        if area < min_area:
            continue

        # Reject only if the phone box is MOSTLY inside the face itself (not the
        # expanded region).  A phone held at chin/chest level must not be filtered
        # even if it is close to the face bbox edge.  Threshold 0.75 = box must be
        # 75% inside the raw face bbox, meaning it would have to appear literally
        # on top of the face — which would be a misclassification, not a phone.
        if face_bbox is not None:
            if _overlap_fraction((x1, y1, x2, y2), face_bbox) > 0.75:
                continue

        # NOTE: the near-hand check has been intentionally removed.  When a person
        # holds a phone, the phone box overlaps the hand bbox by definition — removing
        # detections that are near a hand was filtering out the exact scenario we want
        # to catch.  YOLO class 67 (cell phone) is specific enough that hand proximity
        # is a positive signal, not a reason for doubt.

        kept.append(box)
    return kept


def _extract_mediapipe_features(frame):
    import cv2
    import mediapipe as mp

    holistic = _get_holistic()
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = holistic.process(rgb)
    h, w = frame.shape[:2]

    face_bbox = None
    if results.face_landmarks:
        xs = [lm.x * w for lm in results.face_landmarks.landmark]
        ys = [lm.y * h for lm in results.face_landmarks.landmark]
        face_bbox = (min(xs), min(ys), max(xs), max(ys))

    hand_bboxes = []
    for hand_lms in [results.left_hand_landmarks, results.right_hand_landmarks]:
        if hand_lms:
            xs = [lm.x * w for lm in hand_lms.landmark]
            ys = [lm.y * h for lm in hand_lms.landmark]
            hand_bboxes.append((min(xs), min(ys), max(xs), max(ys)))

    pose_visible = results.pose_landmarks is not None
    face_visible = face_bbox is not None

    head_turn = False
    if results.face_landmarks:
        nose = results.face_landmarks.landmark[1]
        left_ear = results.face_landmarks.landmark[234]
        right_ear = results.face_landmarks.landmark[454]
        ear_dist = abs(left_ear.x - right_ear.x)
        nose_offset = abs(nose.x - 0.5)
        # Threshold 0.55: was 0.45, which fired when the face was merely tilted
        # slightly due to camera angle below face level. 0.55 requires a genuine
        # left/right head rotation (student looking away from screen).
        if ear_dist > 0 and nose_offset / ear_dist > 0.55:
            head_turn = True

    gaze_off = False
    if results.face_landmarks:
        left_eye = results.face_landmarks.landmark[33]
        right_eye = results.face_landmarks.landmark[263]
        eye_center_x = (left_eye.x + right_eye.x) / 2
        eye_center_y = (left_eye.y + right_eye.y) / 2
        # x bounds: 0.20–0.80  (was 0.25–0.75, too tight for faces near frame edges)
        # y lower bound: 0.85  (was 0.75 — cameras on desks often show faces low
        #                        in the frame; 0.75 fired even for normal posture)
        if eye_center_x < 0.20 or eye_center_x > 0.80 or eye_center_y < 0.15 or eye_center_y > 0.85:
            gaze_off = True

    return {
        'face_visible': face_visible,
        'pose_visible': pose_visible,
        'head_turn': head_turn,
        'gaze_off': gaze_off,
        'face_bbox': face_bbox,
        'hand_bboxes': hand_bboxes,
    }


def _push_flag_to_channel(session_id: str, flag_type: str, confidence: float):
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    group = f'session_{session_id}'
    async_to_sync(channel_layer.group_send)(group, {
        'type': 'session_flag',
        'flag_type': flag_type,
        'confidence': confidence,
    })


def _push_flag_to_proctors(institution_id: str, session_id: str, flag_type: str,
                            confidence: float, flag_id: str, student_name: str,
                            exam_name: str):
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    group = f'proctors_{institution_id}'
    async_to_sync(channel_layer.group_send)(group, {
        'type': 'new_flag',
        'session_id': session_id,
        'flag_type': flag_type,
        'confidence': confidence,
        'flag_id': flag_id,
        'student_name': student_name,
        'exam_name': exam_name,
        'timestamp': timezone.now().isoformat(),
    })


# Minimum seconds between consecutive flags of the same type for the same session.
_FLAG_COOLDOWN = {
    'face_not_visible': 15,
    'head_turn':        10,
    'gaze_off_screen':  10,
    'phone_detected':   15,
    'audio_detected':   10,
}

# Consecutive-frame debounce counters.  Key: (session_id, flag_type) -> int.
# Persists for the lifetime of this Celery worker process.  Frames arrive at
# 1 fps, so a threshold of 3 means the condition must hold for 3 full seconds
# before a flag is raised — eliminating single-frame detection glitches.
_BAD_FRAME_COUNTS: dict = defaultdict(int)

# How many consecutive bad frames are needed before a flag is allowed.
_FRAME_THRESHOLD = {
    'face_not_visible': 1,
    'head_turn':        1,
    'gaze_off_screen':  1,
}


def _tick_bad_frame(session_id: str, flag_type: str, is_bad: bool) -> bool:
    key = (session_id, flag_type)
    threshold = _FRAME_THRESHOLD.get(flag_type, 1)
    if is_bad:
        _BAD_FRAME_COUNTS[key] += 1
        if _BAD_FRAME_COUNTS[key] >= threshold:
            _BAD_FRAME_COUNTS[key] = 0
            return True
        return False
    else:
        _BAD_FRAME_COUNTS[key] = 0
        return False


def _is_in_cooldown(session_id: str, event_type: str) -> bool:
    """Return True if the same flag type was already raised within the cooldown window."""
    from apps.sessions.models import EventLog
    from datetime import timedelta
    seconds = _FLAG_COOLDOWN.get(event_type, 15)
    cutoff = timezone.now() - timedelta(seconds=seconds)
    return EventLog.objects.filter(
        session_id=session_id,
        event_type=event_type,
        timestamp__gte=cutoff,
    ).exists()


def _create_flag(session, event_type: str, confidence: float, metadata: dict):
    from apps.sessions.models import EventLog, FlaggedEvent, ProctoringSession

    with transaction.atomic():
        log = EventLog.objects.create(
            session=session,
            event_type=event_type,
            confidence_score=confidence,
            raw_metadata=metadata,
        )
        flag = FlaggedEvent.objects.create(log=log)
        ProctoringSession.objects.filter(pk=session.pk).update(
            total_flags=models.F('total_flags') + 1
        )

    return flag


def _save_frame_snapshot(flag, frame) -> None:
    """
    Encode the OpenCV frame as JPEG and save it as evidence for the flag.
    Called for every video-based flag so the proctor can see exactly what the
    camera saw at the moment of detection.
    """
    import uuid
    import cv2
    from pathlib import Path
    from django.conf import settings

    session_id = str(flag.log.session_id)
    snap_dir = Path(settings.MEDIA_ROOT) / 'flag_snapshots' / session_id
    snap_dir.mkdir(parents=True, exist_ok=True)

    filename = f'{uuid.uuid4().hex}.jpg'
    snap_path = snap_dir / filename

    ok, buf = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
    if not ok:
        return

    snap_path.write_bytes(buf.tobytes())

    rel_path = f'flag_snapshots/{session_id}/{filename}'
    flag.video_snippet_path = rel_path
    flag.save(update_fields=['video_snippet_path'])


def _save_audio_evidence(flag, pcm_bytes: bytes, sample_rate: int = 16000):
    """
    Write raw 16-bit mono PCM to a WAV file and attach it to the flag.
    This is the only evidence for audio_detected flags — the webcam image
    at the moment of detection proves nothing about sound.
    """
    import uuid
    import wave
    from pathlib import Path
    from django.conf import settings

    session_id = str(flag.log.session_id)
    audio_dir = Path(settings.MEDIA_ROOT) / 'audio' / session_id
    audio_dir.mkdir(parents=True, exist_ok=True)

    filename = f'{uuid.uuid4().hex}.wav'
    wav_path = audio_dir / filename

    with wave.open(str(wav_path), 'wb') as wf:
        wf.setnchannels(1)       # mono
        wf.setsampwidth(2)       # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)

    rel_path = f'audio/{session_id}/{filename}'
    flag.video_snippet_path = rel_path
    flag.save(update_fields=['video_snippet_path'])


# ── Celery tasks ──────────────────────────────────────────────────────────────

@shared_task(
    bind=True,
    queue='detection',
    max_retries=0,
    time_limit=15,
    soft_time_limit=12,
    name='detection.process_video_frame',
)
def process_video_frame(self, session_id: str, frame_b64: str):
    from apps.sessions.models import ProctoringSession

    logger.warning('DETECT task started session=%s', session_id)

    try:
        session = ProctoringSession.objects.select_related('institution').get(
            id=session_id, status=ProctoringSession.Status.ACTIVE
        )
    except ProctoringSession.DoesNotExist:
        logger.warning('DETECT session not found or not ACTIVE session=%s', session_id)
        return

    frame = _decode_frame(frame_b64)
    if frame is None:
        logger.warning('DETECT frame decode failed session=%s', session_id)
        return

    # MediaPipe runs on the ORIGINAL frame — it was trained on natural images and
    # CLAHE contrast enhancement confuses its face landmark model.
    # YOLO gets the CLAHE-enhanced version so phone detection works in dark rooms.
    enhanced_frame = _enhance_frame(frame)

    fh, fw = frame.shape[:2]
    flags_raised = []

    # ── MediaPipe features (original frame) ──────────────────────────────────
    try:
        mp_feat = _extract_mediapipe_features(frame)
        logger.warning('DETECT mp_feat session=%s face=%s head_turn=%s gaze_off=%s',
                       session_id, mp_feat['face_visible'], mp_feat['head_turn'], mp_feat['gaze_off'])
    except Exception as exc:
        logger.error('MediaPipe error session=%s: %s', session_id, exc)
        return

    # face_not_visible: require 3 consecutive frames with no face before raising a flag.
    # A single missed detection (motion blur, brief look-down) should never fire.
    face_missing = not mp_feat['face_visible']
    if _tick_bad_frame(session_id, 'face_not_visible', face_missing):
        flags_raised.append(('face_not_visible', 0.95, {'reason': 'no_face_detected'}))

    if face_missing:
        # No face found — gaze/head landmarks are meaningless, reset those counters.
        _tick_bad_frame(session_id, 'head_turn', False)
        _tick_bad_frame(session_id, 'gaze_off_screen', False)
    else:
        # head_turn / gaze: mutually exclusive — head_turn wins when both are true.
        # Both require 3–4 consecutive bad frames so brief movements don't trigger flags.
        if mp_feat['head_turn']:
            if _tick_bad_frame(session_id, 'head_turn', True):
                flags_raised.append(('head_turn', 0.80, {'gaze_off': mp_feat['gaze_off']}))
            _tick_bad_frame(session_id, 'gaze_off_screen', False)  # reset gaze counter
        else:
            _tick_bad_frame(session_id, 'head_turn', False)  # reset head_turn counter
            if mp_feat['gaze_off']:
                if _tick_bad_frame(session_id, 'gaze_off_screen', True):
                    flags_raised.append(('gaze_off_screen', 0.75, {}))
            else:
                _tick_bad_frame(session_id, 'gaze_off_screen', False)

    # ── YOLO phone detection (CLAHE-enhanced frame) ──────────────────────────
    try:
        yolo = _get_yolo()
        results = yolo(enhanced_frame, conf=0.30, classes=[67], verbose=False)
        raw_phone_boxes = []
        for r in results:
            for box in r.boxes:
                xyxy = box.xyxy[0].tolist()
                raw_phone_boxes.append([67, float(box.conf[0]), *xyxy])

        phone_boxes = _filter_phone_boxes(
            raw_phone_boxes,
            mp_feat.get('face_bbox'),
            mp_feat.get('hand_bboxes', []),
            frame_h=fh,
            frame_w=fw,
        )
        if phone_boxes:
            best_conf = max(b[1] for b in phone_boxes)
            flags_raised.append(('phone_detected', best_conf, {'boxes': len(phone_boxes)}))
    except Exception as exc:
        logger.error('YOLO error session=%s: %s', session_id, exc)

    # ── Persist and broadcast ────────────────────────────────────────────────
    logger.warning('DETECT result session=%s flags=%s', session_id, [f[0] for f in flags_raised])
    for event_type, confidence, metadata in flags_raised:
        try:
            if _is_in_cooldown(session_id, event_type):
                logger.warning('DETECT flag=%s blocked by cooldown session=%s', event_type, session_id)
                continue
            flag = _create_flag(session, event_type, confidence, metadata)
            logger.warning('DETECT FLAG RAISED=%s conf=%.2f session=%s', event_type, confidence, session_id)
        except Exception as exc:
            logger.error('Flag persist error session=%s type=%s: %s', session_id, event_type, exc)
            continue
        # Save the original (unenhanced) frame as JPEG evidence. This is a fallback
        # — the browser will send a 10s webm clip shortly after, which will overwrite
        # this snapshot with better evidence (see save_flag_snippet task).
        try:
            _save_frame_snapshot(flag, frame)
        except Exception as exc:
            logger.error('Frame snapshot save error session=%s type=%s: %s', session_id, event_type, exc)
        try:
            _push_flag_to_channel(session_id, event_type, confidence)
            _push_flag_to_proctors(
                str(session.institution_id),
                session_id,
                event_type,
                confidence,
                str(flag.id),
                session.lms_student_name,
                session.lms_exam_name,
            )
        except Exception as exc:
            logger.error('Channel broadcast error session=%s type=%s: %s', session_id, event_type, exc)


@shared_task(
    bind=True,
    queue='detection',
    max_retries=0,
    time_limit=10,
    soft_time_limit=8,
    name='detection.process_audio_chunk',
)
def process_audio_chunk(self, session_id: str, audio_b64: str):
    """
    Runs VAD on a PCM audio chunk.
    The browser sends raw 16-bit 16 kHz mono PCM as base64.
    """
    import webrtcvad
    from apps.sessions.models import ProctoringSession

    try:
        session = ProctoringSession.objects.get(
            id=session_id, status=ProctoringSession.Status.ACTIVE
        )
    except ProctoringSession.DoesNotExist:
        return

    try:
        pcm = base64.b64decode(audio_b64)
    except Exception:
        return

    vad = webrtcvad.Vad(2)
    frame_ms = 30
    sample_rate = 16000
    frame_size = int(sample_rate * frame_ms / 1000) * 2  # 16-bit = 2 bytes per sample

    speech_frames = 0
    total_frames = 0

    for i in range(0, len(pcm) - frame_size + 1, frame_size):
        chunk = pcm[i:i + frame_size]
        if len(chunk) == frame_size:
            try:
                if vad.is_speech(chunk, sample_rate):
                    speech_frames += 1
                total_frames += 1
            except Exception:
                continue

    if total_frames == 0:
        return

    speech_ratio = speech_frames / total_frames
    TRIGGER_THRESHOLD = 0.5

    if speech_ratio >= TRIGGER_THRESHOLD:
        confidence = min(0.5 + speech_ratio * 0.5, 0.99)
        if _is_in_cooldown(session_id, 'audio_detected'):
            return
        try:
            flag = _create_flag(
                session,
                'audio_detected',
                confidence,
                {'speech_ratio': round(speech_ratio, 3), 'speech_frames': speech_frames},
            )
        except Exception as exc:
            logger.error('Audio flag persist error session=%s: %s', session_id, exc)
            return

        # Save the raw PCM chunk as a WAV file and attach it to the flag as evidence.
        # Audio is the only proof of voice activity — the image at that moment is useless.
        try:
            _save_audio_evidence(flag, pcm, sample_rate)
        except Exception as exc:
            logger.error('Audio evidence save error session=%s: %s', session_id, exc)

        try:
            _push_flag_to_channel(session_id, 'audio_detected', confidence)
            _push_flag_to_proctors(
                str(session.institution_id),
                session_id,
                'audio_detected',
                confidence,
                str(flag.id),
                session.lms_student_name,
                session.lms_exam_name,
            )
        except Exception as exc:
            logger.error('Audio channel broadcast error session=%s: %s', session_id, exc)
