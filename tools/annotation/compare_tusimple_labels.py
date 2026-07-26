#!/usr/bin/env python3
"""Compare manually-drawn labelme lane annotations against official TuSimple labels.

For each labelme *.json in --sample-dir, fits a line x = m*y + b through the
drawn points for every "Lane" shape, evaluates it at the official h_samples
(restricted to the y-range the user actually drew), and greedily matches user
lanes to official lanes by mean absolute pixel error. This is a pipeline/
calibration check, not a model accuracy metric.
"""

import argparse
import json
from pathlib import Path

import numpy as np


def fit_line_x_of_y(points):
    ys = np.array([p[1] for p in points])
    xs = np.array([p[0] for p in points])
    m, b = np.polyfit(ys, xs, 1)
    return m, b, ys.min(), ys.max()


def load_labelme_lanes(json_path: Path):
    data = json.loads(json_path.read_text(encoding="utf-8"))
    lanes = []
    for shape in data["shapes"]:
        if shape["label"].lower() != "lane":
            continue
        if len(shape["points"]) < 2:
            continue
        lanes.append(fit_line_x_of_y(shape["points"]))
    return lanes, data["imagePath"]


def official_lanes_at_samples(entry):
    h_samples = entry["h_samples"]
    lanes = []
    for lane_xs in entry["lanes"]:
        points = [(x, y) for x, y in zip(lane_xs, h_samples) if x != -2]
        if points:
            lanes.append(points)
    return lanes


def mean_abs_error(user_lane, official_points):
    m, b, y_min, y_max = user_lane
    diffs = []
    for x_official, y in official_points:
        if y < y_min or y > y_max:
            continue
        x_pred = m * y + b
        diffs.append(abs(x_pred - x_official))
    if not diffs:
        return None
    return sum(diffs) / len(diffs), len(diffs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-dir", required=True, type=Path,
                         help="Directory produced by prepare_tusimple_sample.py, now containing labelme *.json files.")
    parser.add_argument("--max-match-error", type=float, default=50.0,
                         help="Reject a match if mean abs error exceeds this many pixels (default 50).")
    args = parser.parse_args()

    official_labels = json.loads((args.sample_dir / "official_labels.json").read_text(encoding="utf-8"))

    for json_path in sorted(args.sample_dir.glob("*.json")):
        if json_path.name == "official_labels.json":
            continue

        user_lanes, image_path = load_labelme_lanes(json_path)
        official_entry = official_labels.get(image_path)
        if official_entry is None:
            print(f"{image_path}: no official label found, skipping")
            continue
        official_lanes = official_lanes_at_samples(official_entry)

        print(f"\n{image_path}: {len(user_lanes)} user lane(s), {len(official_lanes)} official lane(s)")

        remaining_official = list(range(len(official_lanes)))
        for i, user_lane in enumerate(user_lanes):
            best = None  # (mean_error, n_points, official_idx)
            for oi in remaining_official:
                result = mean_abs_error(user_lane, official_lanes[oi])
                if result is None:
                    continue
                mean_err, n_points = result
                if best is None or mean_err < best[0]:
                    best = (mean_err, n_points, oi)
            if best is None:
                print(f"  user lane {i}: no overlapping official lane in its y-range")
                continue
            mean_err, n_points, oi = best
            if mean_err > args.max_match_error:
                print(f"  user lane {i}: best candidate is official lane {oi} but "
                      f"{mean_err:.1f}px exceeds --max-match-error={args.max_match_error:.0f}px; "
                      "treating as unmatched (likely a missed or extra lane)")
                continue
            remaining_official.remove(oi)
            print(f"  user lane {i} <-> official lane {oi}: "
                  f"mean abs error = {mean_err:.1f}px over {n_points} h_samples")

        if remaining_official:
            print(f"  {len(remaining_official)} official lane(s) had no matching user lane: {remaining_official}")


if __name__ == "__main__":
    main()
