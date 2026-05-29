import csv
import os
from pathlib import Path
import re

import cv2
import matplotlib.pyplot as plt
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent
OEP_BASE = ROOT_DIR / "oep-dataset" / "OEP database"
OUTPUT_DIR = ROOT_DIR / "oep-dataset" / "label_visualizations"


def parse_gt_file(gt_path):
    intervals = []
    with open(gt_path, "r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            parts = re.split(r"\s+", line)
            if len(parts) < 3:
                continue
            try:
                start = float(parts[0])
                end = float(parts[1])
                cheat_type = parts[2]
            except ValueError:
                continue
            if end <= start:
                continue
            intervals.append({"start": start, "end": end, "cheat_type": cheat_type})
    intervals.sort(key=lambda x: x["start"])
    return intervals


def get_video_duration_seconds(video_path):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return None
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    cap.release()
    if fps <= 0 or frame_count <= 0:
        return None
    return frame_count / fps


def infer_non_cheat_intervals(cheat_intervals, total_duration=None):
    non_cheat = []
    previous_end = 0.0
    for interval in cheat_intervals:
        if interval["start"] > previous_end:
            non_cheat.append({"start": previous_end, "end": interval["start"]})
        previous_end = max(previous_end, interval["end"])

    if total_duration is not None and total_duration > previous_end:
        non_cheat.append({"start": previous_end, "end": total_duration})

    return non_cheat


def build_subject_summary(subject_dir):
    gt_path = subject_dir / "gt.txt"
    if not gt_path.exists():
        return None

    cheat_intervals = parse_gt_file(gt_path)
    if not cheat_intervals:
        return None

    durations = []
    for ext in ["*.avi"]:
        for path in subject_dir.glob(ext):
            duration = get_video_duration_seconds(path)
            if duration is not None:
                durations.append(duration)

    total_duration = min(durations) if durations else None
    non_cheat_intervals = infer_non_cheat_intervals(cheat_intervals, total_duration)

    rows = []
    for interval in cheat_intervals:
        rows.append({
            "subject": subject_dir.name,
            "source": "groundtruth",
            "start": interval["start"],
            "end": interval["end"],
            "duration": interval["end"] - interval["start"],
            "label": "cheat",
            "cheat_type": interval["cheat_type"],
        })
    for interval in non_cheat_intervals:
        rows.append({
            "subject": subject_dir.name,
            "source": "groundtruth",
            "start": interval["start"],
            "end": interval["end"],
            "duration": interval["end"] - interval["start"],
            "label": "non-cheat",
            "cheat_type": "0",
        })

    return {
        "subject": subject_dir.name,
        "cheat_intervals": cheat_intervals,
        "non_cheat_intervals": non_cheat_intervals,
        "total_duration": total_duration,
        "rows": rows,
    }


def plot_subject_timeline(summary, save_path):
    fig, ax = plt.subplots(figsize=(10, 2.5))
    cheat_intervals = summary["cheat_intervals"]
    non_cheat_intervals = summary["non_cheat_intervals"]
    total_duration = summary["total_duration"]

    def draw_intervals(intervals, color, label):
        for interval in intervals:
            ax.barh(0, interval["end"] - interval["start"], left=interval["start"],
                    height=0.4, color=color, alpha=0.8, label=label)
            label = None

    draw_intervals(non_cheat_intervals, "tab:green", "non-cheat")
    draw_intervals(cheat_intervals, "tab:red", "cheat")

    ax.set_title(f"Cheat timeline for {summary['subject']}")
    ax.set_xlabel("Time (seconds)")
    ax.set_yticks([])
    if total_duration is not None:
        ax.set_xlim(0, total_duration)
    ax.grid(axis="x", linestyle="--", alpha=0.4)

    handles, labels = ax.get_legend_handles_labels()
    by_label = dict(zip(labels, handles))
    ax.legend(by_label.values(), by_label.keys(), loc="upper right")

    fig.tight_layout()
    fig.savefig(save_path)
    plt.close(fig)


def save_label_csv(rows, save_path, sort_by=None):
    df = pd.DataFrame(rows)
    if sort_by is not None:
        df = df.sort_values(by=sort_by)
    df.to_csv(save_path, index=False)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    subjects = sorted([p for p in OEP_BASE.iterdir() if p.is_dir() and p.name.startswith("subject")])
    all_rows = []
    summary_rows = []

    for subject_dir in subjects:
        summary = build_subject_summary(subject_dir)
        if summary is None:
            print(f"Skipping {subject_dir.name}: no ground truth or no valid intervals")
            continue

        all_rows.extend(summary["rows"])
        summary_rows.append({
            "subject": summary["subject"],
            "num_cheat_intervals": len(summary["cheat_intervals"]),
            "num_non_cheat_intervals": len(summary["non_cheat_intervals"]),
            "total_duration": summary["total_duration"],
            "total_cheat_time": sum(i["end"] - i["start"] for i in summary["cheat_intervals"]),
        })

        plot_path = OUTPUT_DIR / f"{subject_dir.name}_timeline.png"
        plot_subject_timeline(summary, plot_path)
        print(f"Saved timeline plot for {subject_dir.name} -> {plot_path}")

    if all_rows:
        save_label_csv(all_rows, OUTPUT_DIR / "oep_label_segments.csv", sort_by=["subject", "start"])
        print(f"Saved label CSV -> {OUTPUT_DIR / 'oep_label_segments.csv'}")

    if summary_rows:
        save_label_csv(summary_rows, OUTPUT_DIR / "oep_subject_summary.csv")
        print(f"Saved subject summary CSV -> {OUTPUT_DIR / 'oep_subject_summary.csv'}")


if __name__ == "__main__":
    main()
