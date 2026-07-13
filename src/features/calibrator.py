"""
Calibration module for rule-based cheating detection.
"""

import numpy as np


class Calibrator:
    def __init__(self, duration: int = 10):
        self.duration = duration
        self.baseline = None
        self._samples = []

    def collect(self, features: dict):
        self._samples.append(features)

    def compute_baseline(self):
        if not self._samples:
            raise RuntimeError("No samples collected for calibration")

        keys = self._samples[0].keys()
        self.baseline = {}
        for key in keys:
            values = [s[key] for s in self._samples
                      if s.get(key) is not None and isinstance(s[key], float)]
            if values:
                self.baseline[key] = {
                    "mean": float(np.mean(values)),
                    "std": max(float(np.std(values)), 0.01),
                }
        return self.baseline

    def is_deviation(self, key: str, value, threshold: float = 3.0) -> bool:
        if value is None:
            return False
        if self.baseline is None or key not in self.baseline:
            return False
        mean = self.baseline[key]["mean"]
        std = self.baseline[key]["std"]
        return abs(value - mean) > threshold * std