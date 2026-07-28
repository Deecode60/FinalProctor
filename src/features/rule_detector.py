"""
Rule-based cheating detection using personal baseline calibration.
Uses fixed per-feature thresholds tuned from real baseline measurements.
"""

import time
from dataclasses import dataclass, field
from typing import Optional

from src.features.calibrator import Calibrator


@dataclass
class DetectionResult:
    is_cheating: bool = False
    flags: list = field(default_factory=list)
    head_deviation: bool = False
    gaze_deviation: bool = False
    multiple_faces: bool = False
    hand_near_face: bool = False
    no_face: bool = False


class RuleDetector:
    GAZE_OFF_DURATION = 1.5
    HEAD_OFF_DURATION = 1.0
    NO_FACE_DURATION  = 1.5
    MULTI_FACE_DURATION = 1.0   # second face must persist 1s to rule out hand/object artifacts
    HAND_FRAMES_THRESHOLD = 15

    HEAD_SIGMA = 7.0   # head_yaw / head_pitch
    GAZE_SIGMA = 3.5   # gaze_dx / gaze_dy

    def __init__(self, calibrator: Calibrator):
        self.calibrator = calibrator
        self._gaze_off_since: Optional[float] = None
        self._head_off_since: Optional[float] = None
        self._no_face_since: Optional[float] = None
        self._multi_face_since: Optional[float] = None
        self._hand_near_face_frames = 0

    def detect(self, features: dict) -> DetectionResult:
        result = DetectionResult()
        flags = []

        face_count = features.get("face_count", 0)

        # ── No face ───────────────────────────────────────────────────────────
        if face_count == 0:
            if self._no_face_since is None:
                self._no_face_since = time.time()
            elif time.time() - self._no_face_since >= self.NO_FACE_DURATION:
                result.no_face = True
                flags.append("Face not visible")
        else:
            self._no_face_since = None

        # ── Multiple faces ────────────────────────────────────────────────────
        # Require the second face to persist for MULTI_FACE_DURATION seconds before
        # flagging — single-frame detections are typically hands or objects (phone backs)
        # that MediaPipe briefly misidentifies as faces.
        if face_count > 1:
            if self._multi_face_since is None:
                self._multi_face_since = time.time()
            elif time.time() - self._multi_face_since >= self.MULTI_FACE_DURATION:
                result.multiple_faces = True
                flags.append(f"Multiple faces detected ({face_count})")
        else:
            self._multi_face_since = None

        # ── Head pose deviation ───────────────────────────────────────────────
        # Uses calibrated personal baseline — thresholds adapt to each person's
        # natural head movement range regardless of pixel scale or camera distance.
        head_deviated = (
            self.calibrator.is_deviation("head_yaw",   features.get("head_yaw"),   self.HEAD_SIGMA) or
            self.calibrator.is_deviation("head_pitch", features.get("head_pitch"), self.HEAD_SIGMA)
        )

        if head_deviated:
            if self._head_off_since is None:
                self._head_off_since = time.time()
            elif time.time() - self._head_off_since >= self.HEAD_OFF_DURATION:
                result.head_deviation = True
                flags.append("Head turned away")
        else:
            self._head_off_since = None

        # ── Gaze deviation ────────────────────────────────────────────────────
        gaze_deviated = (
            self.calibrator.is_deviation("gaze_dx", features.get("gaze_dx"), self.GAZE_SIGMA) or
            self.calibrator.is_deviation("gaze_dy", features.get("gaze_dy"), self.GAZE_SIGMA)
        )

        if gaze_deviated:
            if self._gaze_off_since is None:
                self._gaze_off_since = time.time()
            elif time.time() - self._gaze_off_since >= self.GAZE_OFF_DURATION:
                result.gaze_deviation = True
                flags.append("Gaze off screen")
        else:
            self._gaze_off_since = None

        # ── Hand near face ────────────────────────────────────────────────────
        # Only flag as suspicious when hand is near the face AND the student is already
        # showing another signal (head turned or gaze off). A hand resting on the chin
        # while looking straight ahead is a normal thinking pose, not cheating.
        if features.get("hand_near_face", False):
            self._hand_near_face_frames += 1
            if (self._hand_near_face_frames >= self.HAND_FRAMES_THRESHOLD
                    and (result.head_deviation or result.gaze_deviation)):
                result.hand_near_face = True
                flags.append("Hand near face")
        else:
            self._hand_near_face_frames = max(0, self._hand_near_face_frames - 1)

        result.is_cheating = any([
            result.no_face,
            result.multiple_faces,
            result.head_deviation,
            result.gaze_deviation,
            result.hand_near_face,
        ])
        result.flags = flags
        return result