#!/usr/bin/env python3
"""Pick a handful of officially-labeled TuSimple frames for manual re-annotation.

Copies the selected images into a flat folder (for labelme) and writes the
matching official TuSimple label entries to a separate JSON file, keyed by
the copied image filename, so a later script can diff a labelme annotation
against the official ground truth.
"""

import argparse
import json
import random
import shutil
from pathlib import Path


def load_jsonl(path: Path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label-file", required=True, type=Path,
                         help="TuSimple label_data_*.json (JSONL) file.")
    parser.add_argument("--dataset-root", required=True, type=Path,
                         help="Directory containing the label file's raw_file paths (e.g. tusimple_hf/).")
    parser.add_argument("--out-dir", required=True, type=Path,
                         help="Output directory for sampled images + official_labels.json.")
    parser.add_argument("--count", type=int, default=3, help="Number of frames to sample.")
    parser.add_argument("--seed", type=int, default=0, help="Random seed for sample selection.")
    args = parser.parse_args()

    entries = load_jsonl(args.label_file)
    available = [e for e in entries if (args.dataset_root / e["raw_file"]).is_file()]
    print(f"{len(available)}/{len(entries)} labeled frames are present under {args.dataset_root} "
          "(this HF mirror only ships a subset of TuSimple's clips).")

    random.Random(args.seed).shuffle(available)
    selected = available[: args.count]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    official_labels = {}

    for entry in selected:
        raw_file = entry["raw_file"]
        src = args.dataset_root / raw_file
        out_name = raw_file.replace("/", "_")
        shutil.copy2(src, args.out_dir / out_name)
        official_labels[out_name] = entry
        print(f"Sampled {raw_file} -> {out_name}")

    labels_path = args.out_dir / "official_labels.json"
    with open(labels_path, "w", encoding="utf-8") as f:
        json.dump(official_labels, f, indent=2)
    print(f"Wrote {len(official_labels)} official label entries to {labels_path}")


if __name__ == "__main__":
    main()
