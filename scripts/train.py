from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sklearn.metrics import confusion_matrix

from src.models.visual_detector import VisualDetector
from src.utils.config import DEFAULTS
from src.utils.metrics import save_confusion_matrix


def main():
    output_dir = Path(DEFAULTS["results_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    detector = VisualDetector()
    print("Loading labels and building dataset...")
    X, y, skipped = detector.build_dataset()
    print(f"Dataset built: {len(X)} samples, skipped {skipped}")
    print(f"Cheat: {y.sum()}, Non-cheat: {(y == 0).sum()}")

    X_train, X_test, y_train, y_test = detector.split(X, y, test_size=0.2)
    print(f"Train: {len(X_train)}, Test: {len(X_test)}")

    print("Training model...")
    detector.train(X_train, y_train)

    print("Evaluating...")
    report, precision, recall, f1 = detector.evaluate(X_test, y_test)
    print(report)
    print(f"Precision: {precision:.4f}  Recall: {recall:.4f}  F1: {f1:.4f}")

    model_path = output_dir / "mediapipe_visual_detector.joblib"
    detector.save(model_path)
    print(f"Saved model: {model_path}")

    metrics_path = output_dir / "mediapipe_metrics.txt"
    with metrics_path.open("w", encoding="utf-8") as f:
        f.write("MediaPipe Visual Detector Metrics\n")
        f.write("==================================\n")
        f.write(report)
        f.write(f"\nPrecision: {precision:.4f}\n")
        f.write(f"Recall:    {recall:.4f}\n")
        f.write(f"F1:        {f1:.4f}\n")
    print(f"Saved metrics: {metrics_path}")

    preds = detector.model.predict(X_test)
    cm = confusion_matrix(y_test, preds)
    save_confusion_matrix(cm, output_dir / "mediapipe_confusion_matrix.png")
    print(f"Saved confusion matrix: {output_dir / 'mediapipe_confusion_matrix.png'}")

    detector.close()


if __name__ == "__main__":
    main()
