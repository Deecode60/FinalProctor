from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DEFAULTS = {
    "label_csv": ROOT / "untracked" / "oep-dataset" / "label_visualizations" / "oep_label_segments.csv",
    "video_root": ROOT / "untracked" / "oep-dataset" / "OEP database",
    "results_dir": ROOT / "untracked" / "phase1_results",
    "frame_samples": 10,
    "crop_size": (64, 64),
    "min_segment_duration": 0.5,
    "csv_dataset":     ROOT / "untracked" / "Students suspicious behaviors detection dataset_V1.csv",
    "perframe_csv":    ROOT / "untracked" / "oep-dataset" / "label_visualizations" / "oep_perframe_features.csv",
}

FACE_CASCADE_PATH = ""  # initialized lazily


def get_face_cascade_path() -> str:
    global FACE_CASCADE_PATH
    if not FACE_CASCADE_PATH:
        import cv2

        FACE_CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    return FACE_CASCADE_PATH
