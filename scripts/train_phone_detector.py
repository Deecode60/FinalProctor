"""
Fine-tune YOLOv8 to detect phones from any angle (including backs).

HOW TO USE — 3 steps:

Step 1: Find a dataset on Roboflow Universe
  1. Go to https://universe.roboflow.com
  2. Search "phone detection" or "mobile phone detection"
  3. Pick a dataset with 500+ images — look for ones that say
     they include backs, sides, and different angles.
     Recommended search: "phone detection back"
  4. Click the dataset -> "Download Dataset"
     -> Format: YOLOv8  ->  "show download code"
  5. Note down: workspace slug, project slug, version number, API key

Step 2: Run this script
  python scripts/train_phone_detector.py ^
      --api-key  YOUR_ROBOFLOW_API_KEY  ^
      --workspace YOUR_WORKSPACE_SLUG   ^
      --project   YOUR_PROJECT_SLUG     ^
      --version   1

  Or if you already downloaded the dataset zip manually:
  python scripts/train_phone_detector.py --dataset-dir path/to/dataset

Step 3: Done
  Model saved to: phase1_results/phone_detector_custom/weights/best.pt
  realtime_detect.py loads it automatically on next run.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.utils.config import DEFAULTS

OUTPUT_DIR  = Path(DEFAULTS["results_dir"])
MODEL_OUT   = OUTPUT_DIR / "phone_detector_custom"


def download_dataset(api_key: str, workspace: str, project: str, version: int) -> Path:
    try:
        from roboflow import Roboflow
    except ImportError:
        print("ERROR: roboflow not installed. Run:  pip install roboflow")
        sys.exit(1)

    print(f"Downloading {workspace}/{project} v{version} from Roboflow...")
    rf      = Roboflow(api_key=api_key)
    proj    = rf.workspace(workspace).project(project)
    dataset = proj.version(version).download("yolov8", location=str(OUTPUT_DIR / "phone_dataset"))
    data_dir = Path(dataset.location)
    print(f"Dataset saved to: {data_dir}")
    return data_dir


def train(data_yaml: Path, epochs: int, batch: int):
    try:
        from ultralytics import YOLO
    except ImportError:
        print("ERROR: ultralytics not installed. Run:  pip install ultralytics")
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"\nFine-tuning YOLOv8n on {data_yaml}")
    print(f"Epochs: {epochs}  Batch: {batch}")
    print("This takes ~30-60 minutes on CPU. Go get a coffee.\n")

    model = YOLO("yolov8n.pt")   # start from COCO pretrained weights
    results = model.train(
        data=str(data_yaml),
        epochs=epochs,
        imgsz=640,
        batch=batch,
        project=str(OUTPUT_DIR),
        name="phone_detector_custom",
        exist_ok=True,
        patience=15,        # stop early if no improvement for 15 epochs
        save_period=10,
        verbose=True,
    )

    best = Path(results.save_dir) / "weights" / "best.pt"
    print(f"\nTraining complete.")
    print(f"Best model: {best}")
    print(f"\nRun realtime_detect.py — it will load this model automatically.")
    return best


def find_data_yaml(dataset_dir: Path) -> Path:
    candidates = list(dataset_dir.glob("*.yaml")) + list(dataset_dir.glob("**/*.yaml"))
    for c in candidates:
        if "data" in c.name.lower() or c.name == "dataset.yaml":
            return c
    if candidates:
        return candidates[0]
    raise FileNotFoundError(f"No .yaml file found in {dataset_dir}")


def main():
    parser = argparse.ArgumentParser(description="Train custom phone back detector")
    parser.add_argument("--api-key",    help="Roboflow API key")
    parser.add_argument("--workspace",  help="Roboflow workspace slug")
    parser.add_argument("--project",    help="Roboflow project slug")
    parser.add_argument("--version",    type=int, default=1, help="Dataset version (default: 1)")
    parser.add_argument("--dataset-dir", help="Path to already-downloaded dataset folder")
    parser.add_argument("--epochs",     type=int, default=60,  help="Training epochs (default: 60)")
    parser.add_argument("--batch",      type=int, default=8,   help="Batch size (default: 8)")
    args = parser.parse_args()

    if args.dataset_dir:
        data_dir = Path(args.dataset_dir)
    elif args.api_key and args.workspace and args.project:
        data_dir = download_dataset(args.api_key, args.workspace, args.project, args.version)
    else:
        parser.print_help()
        print("\nERROR: Provide either --dataset-dir OR all of --api-key, --workspace, --project")
        sys.exit(1)

    data_yaml = find_data_yaml(data_dir)
    print(f"Using dataset config: {data_yaml}")
    train(data_yaml, epochs=args.epochs, batch=args.batch)


if __name__ == "__main__":
    main()
