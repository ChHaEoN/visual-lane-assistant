#!/usr/bin/env python3
"""Validate a sensor_recorder CSV log's timestamp and frame_id integrity."""

import argparse
import csv
import statistics
import sys
from datetime import datetime


def parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def validate(rows, expected_fps=None, max_invalid_ratio=0.05, max_consecutive_invalid=10):
    issues = []
    warnings = []
    stats = {"total_rows": len(rows)}

    if not rows:
        issues.append("Log file has no data rows.")
        return issues, warnings, stats

    frame_id_gaps = []
    frame_id_disorder = []
    ts_nonmonotonic = []
    intervals_ms = []

    prev_frame_id = None
    prev_ts = None
    invalid_count = 0
    consecutive_invalid = 0
    max_consecutive_invalid_seen = 0

    for row in rows:
        frame_id = int(row["frame_id"])
        ts = parse_timestamp(row["sensor_timestamp_utc"])
        valid = row["frame_validity"].strip().lower() == "true"

        if prev_frame_id is not None:
            delta_id = frame_id - prev_frame_id
            if delta_id <= 0:
                frame_id_disorder.append((prev_frame_id, frame_id))
            elif delta_id > 1:
                frame_id_gaps.append((prev_frame_id, frame_id, delta_id - 1))

        if prev_ts is not None:
            delta_ms = (ts - prev_ts).total_seconds() * 1000.0
            if delta_ms <= 0:
                ts_nonmonotonic.append((prev_frame_id, frame_id, delta_ms))
            elif prev_frame_id is not None and frame_id - prev_frame_id == 1:
                intervals_ms.append(delta_ms)

        consecutive_invalid = 0 if valid else consecutive_invalid + 1
        if not valid:
            invalid_count += 1
        max_consecutive_invalid_seen = max(max_consecutive_invalid_seen, consecutive_invalid)

        prev_frame_id = frame_id
        prev_ts = ts

    total = stats["total_rows"]
    invalid_ratio = invalid_count / total

    stats.update({
        "invalid_count": invalid_count,
        "invalid_ratio": invalid_ratio,
        "max_consecutive_invalid": max_consecutive_invalid_seen,
        "frame_id_gaps": frame_id_gaps,
        "frame_id_disorder": frame_id_disorder,
        "ts_nonmonotonic": ts_nonmonotonic,
        "intervals_ms": intervals_ms,
    })

    if intervals_ms:
        nominal_ms = (1000.0 / expected_fps) if expected_fps else statistics.median(intervals_ms)
        anomalous = [d for d in intervals_ms if abs(d - nominal_ms) > nominal_ms * 0.5]
        stats.update({
            "interval_mean_ms": statistics.mean(intervals_ms),
            "interval_median_ms": statistics.median(intervals_ms),
            "interval_min_ms": min(intervals_ms),
            "interval_max_ms": max(intervals_ms),
            "interval_stddev_ms": statistics.pstdev(intervals_ms) if len(intervals_ms) > 1 else 0.0,
            "nominal_interval_ms": nominal_ms,
            "anomalous_interval_count": len(anomalous),
        })

    if frame_id_disorder:
        issues.append(
            f"{len(frame_id_disorder)} out-of-order/duplicate frame_id event(s) (log integrity issue)."
        )
    if ts_nonmonotonic:
        issues.append(
            f"{len(ts_nonmonotonic)} non-monotonic timestamp event(s) (clock went backwards)."
        )
    if frame_id_gaps:
        missing_total = sum(g[2] for g in frame_id_gaps)
        warnings.append(
            f"{len(frame_id_gaps)} frame_id gap(s) totaling {missing_total} missing row(s) "
            "(missing log rows, not the same as frame_validity=false)."
        )
    if invalid_ratio > max_invalid_ratio:
        warnings.append(
            f"invalid-frame ratio {invalid_ratio:.1%} exceeds {max_invalid_ratio:.0%} threshold."
        )
    if max_consecutive_invalid_seen >= max_consecutive_invalid:
        warnings.append(
            f"longest consecutive invalid-frame run is {max_consecutive_invalid_seen} "
            f"(>= {max_consecutive_invalid})."
        )
    if stats.get("anomalous_interval_count", 0) > 0:
        warnings.append(
            f"{stats['anomalous_interval_count']} frame interval(s) deviate >50% from "
            f"nominal {stats.get('nominal_interval_ms', 0):.1f} ms."
        )

    return issues, warnings, stats


def print_report(stats, issues, warnings):
    print(f"Rows: {stats.get('total_rows', 0)}")
    print(f"Invalid frames: {stats.get('invalid_count', 0)} ({stats.get('invalid_ratio', 0):.2%})")
    print(f"Longest consecutive invalid run: {stats.get('max_consecutive_invalid', 0)}")
    print(f"Frame_id gaps: {len(stats.get('frame_id_gaps', []))}")
    print(f"Frame_id disorder/duplicates: {len(stats.get('frame_id_disorder', []))}")
    print(f"Timestamp non-monotonic events: {len(stats.get('ts_nonmonotonic', []))}")
    if "interval_mean_ms" in stats:
        print(
            f"Interval (ms) mean={stats['interval_mean_ms']:.2f} "
            f"median={stats['interval_median_ms']:.2f} min={stats['interval_min_ms']:.2f} "
            f"max={stats['interval_max_ms']:.2f} stddev={stats['interval_stddev_ms']:.2f}"
        )
        print(
            f"Nominal interval: {stats['nominal_interval_ms']:.2f} ms  |  "
            f"anomalous intervals: {stats['anomalous_interval_count']}"
        )

    print()
    if issues:
        print("ISSUES (fail):")
        for item in issues:
            print(f"  - {item}")
    if warnings:
        print("WARNINGS:")
        for item in warnings:
            print(f"  - {item}")
    if not issues and not warnings:
        print("No issues found.")


def main():
    parser = argparse.ArgumentParser(
        description="Validate a sensor_recorder CSV log's timestamps and frame integrity."
    )
    parser.add_argument("--log", required=True, help="Path to sensor_recorder CSV log.")
    parser.add_argument(
        "--expected-fps", type=float, default=None,
        help="Expected capture fps; defaults to inferring from median interval.",
    )
    parser.add_argument(
        "--max-invalid-ratio", type=float, default=0.05,
        help="Warn if invalid-frame ratio exceeds this fraction (default 0.05).",
    )
    parser.add_argument(
        "--max-consecutive-invalid", type=int, default=10,
        help="Warn if consecutive invalid frames reach this count (default 10).",
    )
    args = parser.parse_args()

    try:
        rows = load_rows(args.log)
    except (OSError, csv.Error) as e:
        print(f"Failed to read log: {e}", file=sys.stderr)
        return 2

    issues, warnings, stats = validate(
        rows,
        expected_fps=args.expected_fps,
        max_invalid_ratio=args.max_invalid_ratio,
        max_consecutive_invalid=args.max_consecutive_invalid,
    )
    print_report(stats, issues, warnings)

    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
