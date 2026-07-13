from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import train_test_split

from src.data.loader import LabelLoader, VideoIndex
from src.data.preprocessor import FramePreprocessor
from src.features.visual import VisualFeatureExtractor
from src.utils.metrics import classification_report_text, compute_binary_scores


class VisualDetector:
    def __init__(self, model=None):
        self.model = model or GradientBoostingClassifier(
            n_estimators=400,
            learning_rate=0.05,
            max_depth=4,
            subsample=0.8,
            random_state=42,
        )
        self.label_loader = LabelLoader()
        self.video_index = VideoIndex()
        self.preprocessor = FramePreprocessor()
        self.feature_extractor = VisualFeatureExtractor()

    def build_sample(self, row, video_map):
        video_path = video_map[row["subject"]]
        fps = self._get_fps(video_path)
        frame_indices = self.preprocessor.sample_frame_indices(row["start"], row["end"], fps)

        frame_features = []
        for frame_index in frame_indices:
            frame = self.preprocessor.read_frame(video_path, frame_index)
            features = self.feature_extractor.extract_from_frame(frame)
            frame_features.append(features)

        if not frame_features:
            raise ValueError("No frames extracted for segment")
        return self.feature_extractor.aggregate(frame_features)

    def _get_fps(self, video_path: Path) -> float:
        import cv2
        capture = cv2.VideoCapture(str(video_path))
        fps = capture.get(cv2.CAP_PROP_FPS)
        capture.release()
        if fps <= 0:
            raise ValueError(f"Unable to read FPS from {video_path}")
        return fps

    def build_dataset(self, csv_path=None, video_root=None):
        label_loader = LabelLoader(csv_path) if csv_path is not None else self.label_loader
        video_index = VideoIndex(video_root) if video_root is not None else self.video_index

        df = label_loader.load()
        video_map = video_index.build_index(df["subject"].unique())

        records = []  # (subject, features, label)
        skipped = 0

        for _, row in df.iterrows():
            if row["subject"] not in video_map:
                skipped += 1
                continue
            try:
                features = self.build_sample(row, video_map)
                records.append({
                    "subject": row["subject"],
                    "features": features,
                    "label": 1 if row["label"] == "cheat" else 0,
                })
            except Exception:
                skipped += 1

        if not records:
            raise RuntimeError("No valid training samples found")

        # Per-subject baseline normalisation: subtract each subject's non-cheat mean.
        # This mirrors the calibration phase in real-time detection — the classifier
        # learns deviations from personal baseline rather than absolute values.
        subjects = set(r["subject"] for r in records)
        baselines = {}
        for subj in subjects:
            non_cheat = np.vstack([
                r["features"] for r in records
                if r["subject"] == subj and r["label"] == 0
            ])
            baselines[subj] = non_cheat.mean(axis=0) if len(non_cheat) > 0 else np.zeros_like(records[0]["features"])

        X = np.vstack([r["features"] - baselines[r["subject"]] for r in records])
        y = np.array([r["label"] for r in records], dtype=np.int32)
        return X, y, skipped

    def train(self, X, y):
        self.model.fit(X, y)
        return self.model

    def evaluate(self, X, y):
        preds = self.model.predict(X)
        report = classification_report_text(y, preds)
        precision, recall, f1 = compute_binary_scores(y, preds)
        return report, precision, recall, f1

    def save(self, output_path: Path):
        joblib.dump(self.model, output_path)

    def load(self, model_path: Path):
        self.model = joblib.load(model_path)
        return self.model

    def split(self, X, y, test_size=0.2):
        return train_test_split(X, y, test_size=test_size, stratify=y, random_state=42)

    def close(self):
        self.feature_extractor.close()
