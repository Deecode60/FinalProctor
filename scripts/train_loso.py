"""
Train visual cheating detector with Leave-One-Subject-Out (LOSO) cross-validation.

Requires: untracked/oep-dataset/label_visualizations/oep_perframe_features.csv
Run extract_perframe.py first to generate that file.

Outputs:
  untracked/phase1_results/loso_metrics.txt    — per-subject and average results
  untracked/phase1_results/perframe_detector.joblib — final model trained on all subjects
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.utils.class_weight import compute_sample_weight
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)

from src.data.perframe_loader import PerFrameLoader, FEATURE_NAMES
from src.utils.config import DEFAULTS
from src.utils.metrics import save_confusion_matrix

OUTPUT_DIR   = Path(DEFAULTS["results_dir"])
PERFRAME_CSV = Path(DEFAULTS["label_csv"]).parent / "oep_perframe_features.csv"


# ── Baseline normalisation ────────────────────────────────────────────────────

def compute_baselines(X: np.ndarray, y: np.ndarray, subjects: np.ndarray) -> dict:
    """Compute per-subject non-cheat mean baseline."""
    baselines = {}
    for s in np.unique(subjects):
        mask = (subjects == s) & (y == 0)
        baselines[s] = X[mask].mean(axis=0) if mask.sum() > 0 else np.zeros(X.shape[1])
    return baselines


def apply_baselines(X: np.ndarray, subjects: np.ndarray, baselines: dict) -> np.ndarray:
    X_norm = X.copy()
    for s, baseline in baselines.items():
        mask = subjects == s
        if mask.sum() > 0:
            X_norm[mask] -= baseline
    return X_norm


def make_model():
    return GradientBoostingClassifier(
        n_estimators=300,
        learning_rate=0.05,
        max_depth=4,
        subsample=0.8,
        random_state=42,
    )


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if not PERFRAME_CSV.exists():
        print(f"ERROR: {PERFRAME_CSV} not found.")
        print("Run:  python scripts/extract_perframe.py")
        sys.exit(1)

    print("Loading per-frame features...")
    loader   = PerFrameLoader(PERFRAME_CSV, window_sec=5)
    X, y, subjects = loader.load()
    unique_subjects = sorted(np.unique(subjects))

    print(f"  Samples:   {len(X)}")
    print(f"  Cheat:     {y.sum()}")
    print(f"  Non-cheat: {(y == 0).sum()}")
    print(f"  Subjects:  {len(unique_subjects)}")
    print(f"  Features:  {X.shape[1]}")
    print()

    # ── LOSO cross-validation ────────────────────────────────────────────────
    fold_results  = []
    all_y_true    = []
    all_y_prob    = []   # store probabilities so we can tune threshold after

    for fold_i, test_subj in enumerate(unique_subjects, 1):
        train_mask = subjects != test_subj
        test_mask  = subjects == test_subj

        X_train, y_train, s_train = X[train_mask], y[train_mask], subjects[train_mask]
        X_test,  y_test            = X[test_mask],  y[test_mask]

        # Normalise: subtract each subject's non-cheat mean
        train_baselines = compute_baselines(X_train, y_train, s_train)
        X_train_n       = apply_baselines(X_train, s_train, train_baselines)

        # Test subject: baseline from their own non-cheat frames
        test_noncheat = y_test == 0
        if test_noncheat.sum() > 0:
            test_baseline = X_test[test_noncheat].mean(axis=0)
        else:
            test_baseline = np.zeros(X.shape[1])
        X_test_n = X_test - test_baseline

        sw    = compute_sample_weight("balanced", y_train)
        model = make_model()
        model.fit(X_train_n, y_train, sample_weight=sw)

        probs = model.predict_proba(X_test_n)[:, 1]
        preds = (probs >= 0.5).astype(int)

        p, r, f1, _ = precision_recall_fscore_support(
            y_test, preds, average="binary", pos_label=1, zero_division=0
        )
        acc = float((preds == y_test).mean())

        fold_results.append({"subject": test_subj, "acc": acc, "p": p, "r": r, "f1": f1,
                              "n_test": len(y_test), "n_cheat": int(y_test.sum())})
        all_y_true.extend(y_test.tolist())
        all_y_prob.extend(probs.tolist())

        print(f"[{fold_i:02d}/{len(unique_subjects)}] {test_subj:12s}  "
              f"Acc={acc:.3f}  P={p:.3f}  R={r:.3f}  F1={f1:.3f}  "
              f"(test={len(y_test)}, cheat={int(y_test.sum())})")

    # ── Aggregate results ─────────────────────────────────────────────────────
    avg_acc = float(np.mean([r["acc"] for r in fold_results]))
    avg_p   = float(np.mean([r["p"]   for r in fold_results]))
    avg_r   = float(np.mean([r["r"]   for r in fold_results]))
    avg_f1  = float(np.mean([r["f1"]  for r in fold_results]))

    all_y_true = np.array(all_y_true)
    all_y_prob = np.array(all_y_prob)

    # Find the threshold that maximises cheat F1 on pooled LOSO predictions
    best_f1, best_thresh = 0.0, 0.5
    for thresh in np.arange(0.1, 0.9, 0.02):
        preds_t = (all_y_prob >= thresh).astype(int)
        _, _, f1_t, _ = precision_recall_fscore_support(
            all_y_true, preds_t, average="binary", pos_label=1, zero_division=0
        )
        if f1_t > best_f1:
            best_f1, best_thresh = f1_t, float(thresh)

    preds_default = (all_y_prob >= 0.50).astype(int)
    preds_optimal = (all_y_prob >= best_thresh).astype(int)

    pooled_report_default = classification_report(
        all_y_true, preds_default, target_names=["non-cheat", "cheat"], zero_division=0)
    pooled_report_optimal = classification_report(
        all_y_true, preds_optimal, target_names=["non-cheat", "cheat"], zero_division=0)

    _, _, cheat_f1_default, _ = precision_recall_fscore_support(
        all_y_true, preds_default, average="binary", pos_label=1, zero_division=0)
    _, _, cheat_f1_optimal, _ = precision_recall_fscore_support(
        all_y_true, preds_optimal, average="binary", pos_label=1, zero_division=0)

    print()
    print("=" * 60)
    print(f"LOSO Results -- {len(unique_subjects)} subjects")
    print("=" * 60)
    print(f"  Avg Accuracy:  {avg_acc:.4f}")
    print(f"  Avg Precision: {avg_p:.4f}")
    print(f"  Avg Recall:    {avg_r:.4f}")
    print(f"  Avg F1:        {avg_f1:.4f}")
    print()
    print(f"Pooled @ threshold=0.50 (cheat F1={cheat_f1_default:.4f}):")
    print(pooled_report_default)
    print(f"Pooled @ threshold={best_thresh:.2f} [optimal] (cheat F1={cheat_f1_optimal:.4f}):")
    print(pooled_report_optimal)

    # Save metrics
    metrics_path = OUTPUT_DIR / "loso_metrics.txt"
    with metrics_path.open("w", encoding="utf-8") as f:
        f.write("LOSO Cross-Validation — Per-Frame Visual Detector\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"Subjects:  {len(unique_subjects)}\n")
        f.write(f"Window:    5 seconds\n")
        f.write(f"Features:  {X.shape[1]}\n\n")
        f.write(f"Avg Accuracy:  {avg_acc:.4f}\n")
        f.write(f"Avg Precision: {avg_p:.4f}\n")
        f.write(f"Avg Recall:    {avg_r:.4f}\n")
        f.write(f"Avg F1 (per-fold avg): {avg_f1:.4f}\n\n")
        f.write(f"Optimal threshold: {best_thresh:.2f}\n")
        f.write(f"Cheat F1 @ 0.50:             {cheat_f1_default:.4f}\n")
        f.write(f"Cheat F1 @ {best_thresh:.2f} (optimal): {cheat_f1_optimal:.4f}\n\n")
        f.write("Pooled report @ threshold=0.50:\n")
        f.write(pooled_report_default)
        f.write(f"\nPooled report @ threshold={best_thresh:.2f} (optimal):\n")
        f.write(pooled_report_optimal)
        f.write("\nPer-subject breakdown (threshold=0.50):\n")
        for r in fold_results:
            f.write(f"  {r['subject']:12s}  Acc={r['acc']:.3f}  "
                    f"P={r['p']:.3f}  R={r['r']:.3f}  F1={r['f1']:.3f}  "
                    f"(n={r['n_test']}, cheat={r['n_cheat']})\n")
    print(f"Saved metrics: {metrics_path}")

    # Confusion matrix on pooled predictions at optimal threshold
    cm = confusion_matrix(all_y_true, preds_optimal)
    cm_path = OUTPUT_DIR / "loso_confusion_matrix.png"
    save_confusion_matrix(cm, cm_path)
    print(f"Saved confusion matrix: {cm_path}")

    # ── Train final model on ALL subjects ─────────────────────────────────────
    print("\nTraining final model on all subjects...")
    all_baselines = compute_baselines(X, y, subjects)
    X_all_norm    = apply_baselines(X, subjects, all_baselines)

    final_model = make_model()
    sw_all = compute_sample_weight("balanced", y)
    final_model.fit(X_all_norm, y, sample_weight=sw_all)

    # Save model AND baselines together so inference can normalise new frames
    model_bundle = {
        "model":          final_model,
        "baselines":      all_baselines,
        "feature_names":  FEATURE_NAMES,
        "window_sec":     5,
        "threshold":      best_thresh,   # optimal cheat-F1 threshold from LOSO
    }
    model_path = OUTPUT_DIR / "perframe_detector.joblib"
    joblib.dump(model_bundle, model_path)
    print(f"Saved model bundle: {model_path}")

    # Feature importances
    print("\nFeature importances:")
    for name, imp in sorted(
        zip(FEATURE_NAMES, final_model.feature_importances_),
        key=lambda x: -x[1],
    ):
        bar = "#" * int(imp * 80)
        print(f"  {name:22s} {imp:.4f}  {bar}")


if __name__ == "__main__":
    main()
