"""
YOLOv8 object detection for exam proctoring.

Two-model strategy:
  1. Custom model (phone_detector_custom/weights/best.pt) — detects phones from
     any angle including backs. Trained via scripts/train_phone_detector.py.
  2. COCO pretrained fallback (YOLOv8s) — detects screen-facing phones, books,
     laptops. Used when no custom model is present.

Run train_phone_detector.py once to enable full phone detection.
"""
from pathlib import Path
import numpy as np

# PyTorch 2.6 changed the default of torch.load's weights_only from False to True,
# which blocks ultralytics' custom model classes from loading. ultralytics is a trusted
# installed package, so we patch torch.load to keep weights_only=False as the default
# whenever it is not explicitly set by the caller.
try:
    import torch as _torch
    _orig_load = _torch.load
    def _compat_load(*args, **kwargs):
        kwargs.setdefault('weights_only', False)
        return _orig_load(*args, **kwargs)
    _torch.load = _compat_load
except Exception:
    pass

# COCO class IDs for items that indicate potential cheating
SUSPICIOUS_CLASSES = {
    63: ("Laptop",      (0, 0, 255)),
    67: ("Phone",       (0, 0, 255)),
    73: ("Book/Notes",  (0, 165, 255)),
}

_CUSTOM_MODEL_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "untracked" / "phase1_results" / "phone_detector_custom" / "weights" / "best.pt"
)


class PhoneDetector:
    """
    Detect unauthorized items in webcam frames.

    Loads custom-trained phone model if available (detects phone backs).
    Falls back to COCO pretrained YOLOv8s (screen-facing phones, books, laptops).
    """

    def __init__(self, model_size: str = "s", conf_threshold: float = 0.50,
                 coco_conf_threshold: float = 0.50):
        self.conf_threshold      = conf_threshold       # custom model (phone backs)
        self.coco_conf_threshold = coco_conf_threshold  # COCO model (higher — avoids background FP)
        self.custom_model   = None
        self.coco_model     = None
        self.available      = False

        try:
            from ultralytics import YOLO

            if _CUSTOM_MODEL_PATH.exists():
                self.custom_model = YOLO(str(_CUSTOM_MODEL_PATH))
                print(f"[ObjectDetector] custom phone model loaded: {_CUSTOM_MODEL_PATH.name}")
            else:
                print(f"[ObjectDetector] no custom model found — run scripts/train_phone_detector.py to enable back-of-phone detection")

            self.coco_model = YOLO(f"yolov8{model_size}.pt")
            print(f"[ObjectDetector] YOLOv8{model_size} COCO loaded (screen-facing phones, books, laptops)")
            self.available = True

        except ImportError:
            print("[ObjectDetector] ultralytics not installed — object detection disabled")

    def detect(self, frame_bgr: np.ndarray) -> dict:
        """
        Detect suspicious objects in a BGR frame.
        Runs custom model (phone backs) + COCO model (books, laptops, screen-facing phones).

        Returns dict with keys:
            phone_detected / phone_confidence
            book_detected  / book_confidence
            laptop_detected / laptop_confidence
            boxes — list of (class_id, label, conf, x1, y1, x2, y2)
        """
        result = {
            "phone_detected":   False, "phone_confidence":  0.0,
            "book_detected":    False, "book_confidence":   0.0,
            "laptop_detected":  False, "laptop_confidence": 0.0,
            "boxes": [],
        }

        if not self.available:
            return result

        # --- Custom model: phone from any angle (if trained) ---
        if self.custom_model is not None:
            self._run_model(self.custom_model, frame_bgr, result,
                            conf_threshold=self.conf_threshold)

        # --- COCO model: screen-facing phone, book, laptop ---
        if self.coco_model is not None:
            self._run_model(self.coco_model, frame_bgr, result,
                            classes=list(SUSPICIOUS_CLASSES.keys()),
                            conf_threshold=self.coco_conf_threshold)

        return result

    def _run_model(self, model, frame_bgr: np.ndarray, result: dict,
                   phone_class_id: int = 67, classes=None, conf_threshold: float = 0.25):
        """Run one YOLO model and merge detections into result."""
        kwargs = {"verbose": False}
        if classes is not None:
            kwargs["classes"] = classes

        for det in model(frame_bgr, **kwargs):
            for box in det.boxes:
                cls_id = int(box.cls[0])
                conf   = float(box.conf[0])
                if conf < conf_threshold:
                    continue
                xyxy = [float(v) for v in box.xyxy[0]]

                # Custom DMS model: class 0 = Cigarette (ignored), class 1 = phone
                if classes is None:
                    if cls_id == 1:
                        label = "Phone"
                        result["boxes"].append((67, label, conf, *xyxy))
                        if conf > result["phone_confidence"]:
                            result["phone_confidence"] = conf
                            result["phone_detected"]   = True
                else:
                    label = SUSPICIOUS_CLASSES.get(cls_id, ("Object", None))[0]
                    result["boxes"].append((cls_id, label, conf, *xyxy))
                    if cls_id == 67 and conf > result["phone_confidence"]:
                        result["phone_confidence"] = conf
                        result["phone_detected"]   = True
                    elif cls_id == 73 and conf > result["book_confidence"]:
                        result["book_confidence"] = conf
                        result["book_detected"]   = True
                    elif cls_id == 63 and conf > result["laptop_confidence"]:
                        result["laptop_confidence"] = conf
                        result["laptop_detected"]   = True

    def draw_boxes(self, frame_bgr: np.ndarray, detection: dict) -> np.ndarray:
        """Draw bounding boxes for all detected objects onto the frame."""
        import cv2
        _colour_map = {k: v[1] for k, v in SUSPICIOUS_CLASSES.items()}
        for (cls_id, label, conf, x1, y1, x2, y2) in detection["boxes"]:
            colour = _colour_map.get(cls_id, (255, 255, 0))
            cv2.rectangle(frame_bgr, (int(x1), int(y1)), (int(x2), int(y2)), colour, 2)
            cv2.putText(
                frame_bgr, f"{label} {conf:.0%}",
                (int(x1), max(int(y1) - 8, 0)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, colour, 2,
            )
        return frame_bgr
