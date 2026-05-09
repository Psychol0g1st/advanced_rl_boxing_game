"""
Retroactive evaluation + chart generation for existing checkpoints.

Run this after training completes (or for any checkpoint) to populate
metrics JSON files and generate charts. Safe to run while training
is active — it only reads checkpoints, never modifies them.

Usage:
    python scripts/evaluate_all.py              # Evaluate all checkpoints, generate all charts
    python scripts/evaluate_all.py --only movement_v1  # Single checkpoint
    python scripts/evaluate_all.py --charts-only       # Only generate charts from existing metrics
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evaluation.metrics import evaluate_checkpoint
from evaluation.charts import (
    generate_all_for_checkpoint,
    generate_comparison_charts,
)

CHECKPOINT_DIR = Path(__file__).resolve().parents[1] / "checkpoints"

# Stage → opponent mapping
STAGE_OPPONENTS = {
    "movement_v1": "scripted",
    "dummy_v1": "idle",
    "basic_v1": "scripted",
}


def evaluate_all(n_episodes: int = 50):
    """Evaluate all existing checkpoints."""
    for name, opponent in STAGE_OPPONENTS.items():
        cp_path = CHECKPOINT_DIR / f"{name}.zip"
        if not cp_path.exists():
            print(f"  Skipping {name} — checkpoint not found")
            continue
        print(f"\n{'=' * 50}")
        print(f"Evaluating: {name} vs '{opponent}' ({n_episodes} episodes)")
        print(f"{'=' * 50}")
        try:
            evaluate_checkpoint(
                checkpoint_path=cp_path,
                opponent=opponent,
                n_episodes=n_episodes,
                verbose=True,
            )
        except Exception as e:
            print(f"  ERROR evaluating {name}: {e}")


def charts_all():
    """Generate all charts from existing metrics."""
    # Per-checkpoint charts
    from evaluation.charts import load_all_metrics
    all_metrics = load_all_metrics()
    for name in sorted(all_metrics):
        print(f"\n{'=' * 50}")
        print(f"Charts for: {name}")
        print(f"{'=' * 50}")
        generate_all_for_checkpoint(name)

    # Comparison charts
    generate_comparison_charts()


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate checkpoints and generate charts"
    )
    parser.add_argument("--only", type=str, help="Only process this checkpoint (e.g., movement_v1)")
    parser.add_argument("--charts-only", action="store_true", help="Only generate charts (skip evaluation)")
    parser.add_argument("--eval-only", action="store_true", help="Only evaluate (skip charts)")
    parser.add_argument("--episodes", type=int, default=50, help="Episodes per checkpoint (default: 50)")
    args = parser.parse_args()

    if args.only:
        if args.charts_only:
            generate_all_for_checkpoint(args.only)
            generate_comparison_charts()
        else:
            cp_path = CHECKPOINT_DIR / f"{args.only}.zip"
            opponent = STAGE_OPPONENTS.get(args.only, "scripted")
            if not cp_path.exists():
                print(f"Checkpoint not found: {cp_path}")
                sys.exit(1)
            evaluate_checkpoint(
                checkpoint_path=cp_path,
                opponent=opponent,
                n_episodes=args.episodes,
                verbose=True,
            )
            if not args.eval_only:
                generate_all_for_checkpoint(args.only)
                generate_comparison_charts()
        return

    if args.charts_only:
        charts_all()
    elif args.eval_only:
        evaluate_all(args.episodes)
    else:
        evaluate_all(args.episodes)
        charts_all()

    print("\nDone! Charts are in:  charts/")
    print("Metrics are in:     metrics/")


if __name__ == "__main__":
    main()
