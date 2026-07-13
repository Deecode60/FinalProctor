from pathlib import Path
from typing import List

import cv2
import numpy as np

from src.utils.config import DEFAULTS


class FramePreprocessor:
    def __init__(self):
        self.frame_samples = DEFAULTS["frame_samples"]

    def sample_frame_indices(self, start: float, end: float, fps: float) -> List[int]:
        if self.frame_samples <= 0 or fps <= 0:
            return []
        duration = max(end - start, 0.0)
        if duration <= 0.0:
            return [int(start * fps)]
        times = np.linspace(start, end, self.frame_samples + 2)[1:-1]
        return [int(round(t * fps)) for t in times]

    def read_frame(self, video_path: Path, frame_index: int) -> np.ndarray:
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise IOError(f"Could not open video {video_path}")
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        frame_index = min(max(frame_index, 0), max(frame_count - 1, 0))
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        success, frame = cap.read()
        cap.release()
        if not success or frame is None:
            raise IOError(f"Unable to read frame {frame_index} from {video_path}")
        return frame
