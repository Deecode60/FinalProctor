from pathlib import Path

import pandas as pd

from src.utils.config import DEFAULTS


class LabelLoader:
    def __init__(self, csv_path: Path = None):
        self.csv_path = csv_path or DEFAULTS["label_csv"]

    def load(self) -> pd.DataFrame:
        df = pd.read_csv(self.csv_path)
        df = df[df["duration"] >= DEFAULTS["min_segment_duration"]].copy()
        df = df[df["label"].isin(["cheat", "non-cheat"])].copy()
        # Type 5 = audio cheating — has no visual signal, drop from visual model
        df = df[~((df["label"] == "cheat") & (df["cheat_type"] == 5))].copy()
        return df.reset_index(drop=True)


class VideoIndex:
    def __init__(self, root_dir: Path = None):
        self.root_dir = root_dir or DEFAULTS["video_root"]

    def find_video_file(self, subject_dir: Path) -> Path:
        matches = list(subject_dir.glob("*.avi"))
        if not matches:
            raise FileNotFoundError(f"No AVI file found in {subject_dir}")
        for video in matches:
            if video.stem.endswith("1") or "webcam" in video.stem.lower():
                return video
        return matches[0]

    def build_index(self, subjects) -> dict:
        video_map = {}
        for subject in subjects:
            subject_dir = self.root_dir / subject
            if not subject_dir.exists():
                continue
            try:
                video_map[subject] = self.find_video_file(subject_dir)
            except FileNotFoundError:
                continue
        return video_map
