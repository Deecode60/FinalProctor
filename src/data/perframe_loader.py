"""
Load per-frame OEP features and convert to windowed training samples.

Uses vectorised pandas rolling — no Python frame-by-frame loop.
~20x faster than the previous iloc-per-frame implementation.

Output feature vector (14 values):
  face_present_rate, max_face_count, multi_face_rate,
  mean_abs_yaw, max_abs_yaw, std_yaw,
  mean_abs_pitch, max_abs_pitch, std_pitch,
  mean_abs_roll, max_abs_roll,
  std_gaze_dx, std_gaze_dy,
  hand_near_face_rate
"""
from pathlib import Path

import numpy as np
import pandas as pd


FEATURE_NAMES = [
    "face_present_rate",
    "max_face_count",
    "multi_face_rate",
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
]


def _window_features(window: pd.DataFrame) -> np.ndarray:
    """Compute the 14-feature vector for a small buffer DataFrame (used at inference time)."""
    def _mean_abs(col): return float(window[col].abs().mean())
    def _max_abs(col):  return float(window[col].abs().max())
    def _std(col):      return float(window[col].std(ddof=0)) if len(window) > 1 else 0.0

    return np.array([
        float(window["face_present"].mean()),
        float(window["face_count"].max()),
        float((window["face_count"] > 1).mean()),
        _mean_abs("head_yaw"),
        _max_abs("head_yaw"),
        _std("head_yaw"),
        _mean_abs("head_pitch"),
        _max_abs("head_pitch"),
        _std("head_pitch"),
        _mean_abs("head_roll"),
        _max_abs("head_roll"),
        _std("gaze_dx"),
        _std("gaze_dy"),
        float(window["hand_near_face"].mean()),
    ], dtype=np.float32)


class PerFrameLoader:
    """Load per-frame features and build windowed training samples."""

    def __init__(self, csv_path: Path, window_sec: int = 5):
        self.csv_path   = csv_path
        self.window_sec = window_sec

    def load(self):
        """
        Returns:
            X        — (n, 14) float32 feature matrix
            y        — (n,) int32 labels (1=cheat, 0=non-cheat)
            subjects — (n,) str array for LOSO splitting
        """
        df = pd.read_csv(self.csv_path)
        w  = self.window_sec

        X_parts, y_parts, subj_parts = [], [], []

        for subject, grp in df.groupby("subject"):
            grp = grp.sort_values("timestamp").reset_index(drop=True)

            roll = lambda s: s.rolling(window=w, center=True, min_periods=1)

            # Vectorised rolling — no Python per-frame loop
            X = np.column_stack([
                roll(grp["face_present"]).mean().values,
                roll(grp["face_count"]).max().values,
                roll((grp["face_count"] > 1).astype(float)).mean().values,
                roll(grp["head_yaw"].abs()).mean().values,
                roll(grp["head_yaw"].abs()).max().values,
                roll(grp["head_yaw"]).std(ddof=0).fillna(0).values,
                roll(grp["head_pitch"].abs()).mean().values,
                roll(grp["head_pitch"].abs()).max().values,
                roll(grp["head_pitch"]).std(ddof=0).fillna(0).values,
                roll(grp["head_roll"].abs()).mean().values,
                roll(grp["head_roll"].abs()).max().values,
                roll(grp["gaze_dx"]).std(ddof=0).fillna(0).values,
                roll(grp["gaze_dy"]).std(ddof=0).fillna(0).values,
                roll(grp["hand_near_face"]).mean().values,
            ]).astype(np.float32)

            y    = (grp["label"] == "cheat").astype(np.int32).values
            subj = np.full(len(grp), subject, dtype=object)

            X_parts.append(X)
            y_parts.append(y)
            subj_parts.append(subj)

        return (
            np.vstack(X_parts),
            np.concatenate(y_parts),
            np.concatenate(subj_parts).astype(str),
        )
