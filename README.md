# FinalProctor Phase 1

This repository implements the first phase of the AI-based online exam proctoring project.

## Phase 1 goal

Build a baseline cheating detection prototype using the OEP dataset.

## What this does

- Loads the generated label CSV from `oep-dataset/label_visualizations/oep_label_segments.csv`
- Samples one video frame from each labeled segment in the webcam videos
- Trains a binary classifier for `cheat` vs `non-cheat`
- Evaluates using precision, recall, F1 score, and confusion matrix

## Usage

1. Install requirements:

```bash
pip install -r requirements.txt
```

2. Run phase 1 training with the new structured package:

```bash
python scripts/train.py
```

3. Run end-to-end phase 1 evaluation after training:

```bash
python scripts/evaluate.py
```

4. Review outputs in `phase1_results/`:

- `phase1_metrics.txt`
- `phase1_evaluation.txt`
- `phase1_visual_detector.joblib`


## Project structure

- `src/` - modular implementation for data loading, preprocessing, feature extraction, and model training
- `scripts/` - training and evaluation entrypoints
- `phase1_results/` - saved models and metric outputs

The current pipeline uses pretrained CNN embeddings from MobileNetV2 for stronger visual features instead of handcrafted HOG descriptors.

> Legacy prototype scripts `phase1_baseline.py` and `phase1_improved.py` remain for reference, but the preferred workflow is now `scripts/train.py` and `scripts/evaluate.py`.
