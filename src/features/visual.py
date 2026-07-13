import cv2
import mediapipe as mp
import numpy as np


class VisualFeatureExtractor:
    """
    Extract facial geometry features using MediaPipe Face Mesh + Hands.

    Feature vector (14 values per segment):
      face_present_rate, max_face_count,
      mean_abs_yaw, max_abs_yaw, std_yaw,
      mean_abs_pitch, max_abs_pitch, std_pitch,
      mean_abs_roll, max_abs_roll,
      std_gaze_dx, std_gaze_dy,
      hand_near_face_rate,
      multi_face_rate
    """

    FEATURE_NAMES = [
        "face_present_rate",
        "max_face_count",
        "mean_abs_yaw",
        "max_abs_yaw",
        "std_yaw",
        "mean_abs_pitch",
        "max_abs_pitch",
        "std_pitch",
        "mean_abs_roll",
        "max_abs_roll",
        "std_gaze_dx",
        "std_gaze_dy",
        "hand_near_face_rate",
        "multi_face_rate",
    ]

    def __init__(self):
        self._face_mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=True,
            max_num_faces=2,
            refine_landmarks=True,
            min_detection_confidence=0.75,
        )
        self._hands = mp.solutions.hands.Hands(
            static_image_mode=True,
            max_num_hands=2,
            min_detection_confidence=0.5,
        )

    def extract_from_frame(self, frame_bgr: np.ndarray) -> dict:
        """Extract features from a single BGR frame."""
        h, w = frame_bgr.shape[:2]
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        face_result = self._face_mesh.process(frame_rgb)
        hand_result = self._hands.process(frame_rgb)

        features = {
            "face_count": 0,
            "head_yaw": None,
            "head_pitch": None,
            "head_roll": None,
            "gaze_dx": None,
            "gaze_dy": None,
            "hand_near_face": False,
        }

        face_y = face_h = 0.0

        if face_result.multi_face_landmarks:
            features["face_count"] = len(face_result.multi_face_landmarks)
            lm = face_result.multi_face_landmarks[0].landmark

            xs = [l.x * w for l in lm]
            ys = [l.y * h for l in lm]
            face_y = float(min(ys))
            face_h = float(max(ys) - min(ys))
            face_w = float(max(xs) - min(xs))

            left_eye_x  = lm[33].x * w
            left_eye_y  = lm[33].y * h
            right_eye_x = lm[263].x * w
            right_eye_y = lm[263].y * h
            nose_tip_x  = lm[1].x * w
            nose_tip_y  = lm[1].y * h

            # Raw pixel displacement (not normalised — preserves magnitude)
            features["head_yaw"]   = float(nose_tip_x - (left_eye_x + right_eye_x) / 2)
            features["head_pitch"] = float(nose_tip_y - (left_eye_y + right_eye_y) / 2)
            features["head_roll"]  = float(np.degrees(np.arctan2(
                right_eye_y - left_eye_y,
                right_eye_x - left_eye_x,
            )))

            if len(lm) > 477:
                pupil_left_x  = lm[468].x * w
                pupil_left_y  = lm[468].y * h
                pupil_right_x = lm[473].x * w
                pupil_right_y = lm[473].y * h
                features["gaze_dx"] = float(
                    (pupil_left_x + pupil_right_x) / 2 - nose_tip_x
                )
                features["gaze_dy"] = float(
                    (pupil_left_y + pupil_right_y) / 2 - nose_tip_y
                )

        if hand_result.multi_hand_landmarks and features["face_count"] > 0:
            for hand_lm in hand_result.multi_hand_landmarks:
                wrist_y = hand_lm.landmark[0].y * h
                if face_y < wrist_y < face_y + face_h:
                    features["hand_near_face"] = True
                    break

        return features

    def aggregate(self, frame_features: list) -> np.ndarray:
        """
        Aggregate per-frame dicts into a 14-dimensional feature vector.
        Uses max and std alongside means so peak deviations are captured.
        """
        if not frame_features:
            return np.zeros(len(self.FEATURE_NAMES), dtype=np.float32)

        n = len(frame_features)

        face_present  = [1.0 if f["face_count"] > 0 else 0.0 for f in frame_features]
        face_counts   = [float(f["face_count"]) for f in frame_features]
        multi_face    = [1.0 if f["face_count"] > 1 else 0.0 for f in frame_features]
        hand_near     = [1.0 if f["hand_near_face"] else 0.0 for f in frame_features]

        def _vals(key):
            return [f[key] for f in frame_features if f[key] is not None]

        def _mean_abs(key):
            v = _vals(key)
            return float(np.mean(np.abs(v))) if v else 0.0

        def _max_abs(key):
            v = _vals(key)
            return float(np.max(np.abs(v))) if v else 0.0

        def _std(key):
            v = _vals(key)
            return float(np.std(v)) if len(v) > 1 else 0.0

        return np.array([
            float(np.mean(face_present)),       # face_present_rate
            float(np.max(face_counts)),          # max_face_count
            _mean_abs("head_yaw"),               # mean_abs_yaw
            _max_abs("head_yaw"),                # max_abs_yaw
            _std("head_yaw"),                    # std_yaw
            _mean_abs("head_pitch"),             # mean_abs_pitch
            _max_abs("head_pitch"),              # max_abs_pitch
            _std("head_pitch"),                  # std_pitch
            _mean_abs("head_roll"),              # mean_abs_roll
            _max_abs("head_roll"),               # max_abs_roll
            _std("gaze_dx"),                     # std_gaze_dx
            _std("gaze_dy"),                     # std_gaze_dy
            float(np.mean(hand_near)),           # hand_near_face_rate
            float(np.mean(multi_face)),          # multi_face_rate
        ], dtype=np.float32)

    def close(self):
        self._face_mesh.close()
        self._hands.close()
