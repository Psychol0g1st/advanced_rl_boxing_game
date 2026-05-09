"""
Chart generator for boxing RL training results.

Reads evaluation metrics JSON and TensorBoard event files, then generates:
  1. Training curves (episode reward, losses, etc.) from TensorBoard logs
  2. Per-checkpoint evaluation summary charts
  3. Multi-checkpoint progress comparison charts

Usage:
    python -m evaluation.charts --all                          # All checkpoints
    python -m evaluation.charts --checkpoint movement_v1      # Single checkpoint
    python -m evaluation.charts --compare                      # Generate comparison chart only
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Attempt imports; degrade gracefully if matplotlib is missing
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAS_MPL = True
except ImportError:
    HAS_MPL = False

try:
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
    HAS_TB = True
except ImportError:
    HAS_TB = False


METRICS_DIR = Path(__file__).resolve().parents[2] / "metrics"
CHARTS_DIR = Path(__file__).resolve().parents[2] / "charts"
LOG_DIR = Path(__file__).resolve().parents[2] / "logs"

CHARTS_DIR.mkdir(exist_ok=True)


# ── Colour palette ─────────────────────────────────────────────────

STAGE_COLORS = {
    "movement": "#6366f1",  # Indigo
    "dummy":    "#8b5cf6",  # Violet
    "scripted": "#ec4899",  # Pink
    "basic":    "#f59e0b",  # Amber
}

BLUE = "#3b82f6"
RED = "#ef4444"
GRAY = "#6b7280"


# ── Helpers ─────────────────────────────────────────────────────────

def load_metrics(checkpoint_name: str) -> dict | None:
    """Load evaluation metrics JSON for a checkpoint."""
    path = METRICS_DIR / f"{checkpoint_name}.json"
    if not path.exists():
        print(f"  (no metrics file: {path})")
        return None
    with open(path) as f:
        return json.load(f)


def load_all_metrics() -> dict[str, dict]:
    """Load all available metrics files."""
    metrics = {}
    for f in sorted(METRICS_DIR.glob("*.json")):
        name = f.stem
        with open(f) as fh:
            metrics[name] = json.load(fh)
    return metrics


def load_tb_data(log_subdir: str) -> dict[str, list[float]]:
    """Parse scalar data from a TensorBoard events file.

    Args:
        log_subdir: Subdirectory under logs/ (e.g., "movement").

    Returns:
        Dict mapping scalar name → list of (step, value) tuples.
    """
    if not HAS_TB:
        return {}

    log_path = LOG_DIR / log_subdir
    if not log_path.exists():
        return {}

    # Find the first PPO_n subdirectory
    ppo_dirs = sorted(log_path.glob("PPO_*"))
    if not ppo_dirs:
        return {}

    events_file = None
    for ppo_dir in ppo_dirs:
        events = sorted(ppo_dir.glob("events.out.tfevents.*"))
        if events:
            events_file = str(events[0])
            break

    if not events_file:
        return {}

    try:
        ea = EventAccumulator(events_file)
        ea.Reload()

        data = {}
        for tag in ea.Tags().get("scalars", []):
            data[tag] = [(s.step, s.value) for s in ea.Scalars(tag)]
        return data
    except Exception as e:
        print(f"  TB parse warning for {log_subdir}: {e}")
        return {}


# ── Chart: Training curves from TensorBoard ────────────────────────

def chart_training_curves(checkpoint_name: str, output_dir: Path):
    """Generate training curves for a single checkpoint stage."""
    if not HAS_MPL:
        print("  matplotlib not available — skipping")
        return

    # Map checkpoint name to log subdirectory
    stage_map = {
        "movement": "movement",
        "dummy": "dummy",
        "scripted": "scripted",
        "basic": "scripted",
    }
    stage = stage_map.get(checkpoint_name.split("_")[0], checkpoint_name)
    tb_data = load_tb_data(stage)

    if not tb_data:
        print(f"  No TB data for stage '{stage}' — skipping training curves")
        return

    # Determine which metrics to plot
    metric_groups = [
        ("rollout/ep_rew_mean", "Episode Reward (mean)"),
        ("train/value_loss", "Value Loss"),
        ("train/policy_gradient_loss", "Policy Loss"),
    ]
    available = [(tag, label) for tag, label in metric_groups if tag in tb_data]

    if not available:
        print(f"  No recognized TB metrics for '{stage}'")
        return

    n_plots = len(available)
    fig, axes = plt.subplots(n_plots, 1, figsize=(10, 3 * n_plots), sharex=True)
    if n_plots == 1:
        axes = [axes]

    color = STAGE_COLORS.get(stage, BLUE)

    for ax, (tag, label) in zip(axes, available):
        steps, values = zip(*tb_data[tag]) if tb_data[tag] else ([], [])
        ax.plot(steps, values, color=color, linewidth=1.2)
        ax.set_ylabel(label)
        ax.set_xlabel("Timestep")
        ax.grid(True, alpha=0.3)
        ax.set_title(f"{label} — {checkpoint_name}")

    fig.suptitle(f"Training Curves — {checkpoint_name}", fontsize=13, fontweight="bold")
    plt.tight_layout()

    out_path = output_dir / f"{checkpoint_name}_training.png"
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Chart: {out_path}")


# ── Chart: Evaluation summary for one checkpoint ───────────────────

def chart_eval_summary(checkpoint_name: str, output_dir: Path):
    """Generate a summary chart for evaluation metrics of one checkpoint."""
    if not HAS_MPL:
        return

    metrics = load_metrics(checkpoint_name)
    if not metrics:
        return

    fig, axes = plt.subplots(2, 2, figsize=(10, 8))
    fig.suptitle(f"Evaluation Summary — {checkpoint_name}", fontsize=13, fontweight="bold")

    # Panel 1: Win/Loss pie
    ax = axes[0, 0]
    sizes = [metrics["wins"], metrics["losses"], metrics["draws"]]
    labels = [f"Wins ({metrics['wins']})", f"Losses ({metrics['losses']})", f"Draws ({metrics['draws']})"]
    colors_pie = [BLUE, RED, GRAY]
    explode = (0.05, 0.05, 0.02)
    wedges, texts, autotexts = ax.pie(
        sizes, labels=labels, colors=colors_pie, explode=explode,
        autopct="%1.1f%%", startangle=90,
    )
    for t in autotexts:
        t.set_fontsize(9)
    ax.set_title(f"Win Rate: {metrics['win_rate']:.1%}")

    # Panel 2: Damage dealt vs received bar
    ax = axes[0, 1]
    categories = ["Damage Dealt", "Damage Received"]
    values = [metrics["avg_damage_dealt"], metrics["avg_damage_received"]]
    bars = ax.bar(categories, values, color=[BLUE, RED], width=0.5)
    ax.set_ylabel("Avg Damage per Episode")
    ax.set_title("Damage Trade")
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1,
                f"{val:.1f}", ha="center", fontsize=10)

    # Panel 3: Combat stats
    ax = axes[1, 0]
    combat_labels = ["Head Hits", "Body Hits", "Knockout %", "Ring Out %"]
    combat_values = [
        metrics["avg_head_hits"],
        metrics["avg_body_hits"],
        metrics["knockout_rate"] * 100,
        metrics["ring_out_rate"] * 100,
    ]
    bars = ax.bar(combat_labels, combat_values, color=[BLUE, "#60a5fa", RED, "#f87171"], width=0.5)
    ax.set_title("Combat Statistics")
    for bar, val in zip(bars, combat_values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3,
                f"{val:.1f}", ha="center", fontsize=9)

    # Panel 4: Reward distribution
    ax = axes[1, 1]
    rewards = [ep["reward"] for ep in metrics["episodes"]]
    ax.hist(rewards, bins=20, color=BLUE, alpha=0.7, edgecolor="white")
    ax.axvline(metrics["avg_reward"], color=RED, linestyle="--", linewidth=2,
               label=f"Mean: {metrics['avg_reward']:.1f}")
    ax.set_xlabel("Episode Reward")
    ax.set_ylabel("Frequency")
    ax.set_title("Reward Distribution")
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    out_path = output_dir / f"{checkpoint_name}_eval.png"
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Chart: {out_path}")


# ── Chart: Multi-checkpoint comparison ─────────────────────────────

def chart_progress_comparison(checkpoint_names: list[str], output_dir: Path):
    """Generate comparison charts across multiple checkpoints."""
    if not HAS_MPL:
        return
    if len(checkpoint_names) < 2:
        print("  Not enough checkpoints for comparison chart")
        return

    all_metrics = load_all_metrics()
    filtered = {k: v for k, v in all_metrics.items() if k in checkpoint_names}

    if not filtered:
        print("  No metrics found for checkpoint comparison")
        return

    # Order by the provided list
    ordered = [(name, filtered[name]) for name in checkpoint_names if name in filtered]

    names = [n for n, _ in ordered]
    win_rates = [m["win_rate"] * 100 for _, m in ordered]
    avg_rewards = [m["avg_reward"] for _, m in ordered]
    avg_damage_dealt = [m["avg_damage_dealt"] for _, m in ordered]
    avg_damage_received = [m["avg_damage_received"] for _, m in ordered]
    avg_ticks = [m["avg_ticks"] for _, m in ordered]

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle("Training Progress Across Checkpoints", fontsize=14, fontweight="bold")

    x = np.arange(len(names))
    width = 0.35

    # Panel 1: Win rate
    ax = axes[0, 0]
    bars = ax.bar(x, win_rates, color=[STAGE_COLORS.get(n.split("_")[0], BLUE) for n in names], width=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=15, ha="right", fontsize=9)
    ax.set_ylabel("Win Rate (%)")
    ax.set_title("Win Rate Progression")
    ax.axhline(y=50, color=GRAY, linestyle="--", alpha=0.5, label="50%")
    for bar, val in zip(bars, win_rates):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1,
                f"{val:.1f}%", ha="center", fontsize=9)
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3, axis="y")

    # Panel 2: Avg reward
    ax = axes[0, 1]
    bars = ax.bar(x, avg_rewards, color=[STAGE_COLORS.get(n.split("_")[0], BLUE) for n in names], width=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=15, ha="right", fontsize=9)
    ax.set_ylabel("Average Reward")
    ax.set_title("Reward Progression")
    for bar, val in zip(bars, avg_rewards):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 5,
                f"{val:.0f}", ha="center", fontsize=9)
    ax.grid(True, alpha=0.3, axis="y")

    # Panel 3: Damage trade
    ax = axes[1, 0]
    x2 = np.arange(len(names))
    b1 = ax.bar(x2 - width / 2, avg_damage_dealt, width, label="Damage Dealt", color=BLUE)
    b2 = ax.bar(x2 + width / 2, avg_damage_received, width, label="Damage Received", color=RED)
    ax.set_xticks(x2)
    ax.set_xticklabels(names, rotation=15, ha="right", fontsize=9)
    ax.set_ylabel("Avg Damage per Episode")
    ax.set_title("Damage Trade Evolution")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3, axis="y")

    # Panel 4: Episode length
    ax = axes[1, 1]
    bars = ax.bar(x, avg_ticks, color=[STAGE_COLORS.get(n.split("_")[0], BLUE) for n in names], width=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=15, ha="right", fontsize=9)
    ax.set_ylabel("Avg Ticks per Episode")
    ax.set_title("Episode Length")
    for bar, val in zip(bars, avg_ticks):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 30,
                f"{val:.0f}", ha="center", fontsize=9)
    ax.grid(True, alpha=0.3, axis="y")

    plt.tight_layout()
    out_path = output_dir / "progress_comparison.png"
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Chart: {out_path}")


# ── Chart: Learning curve comparison across stages ─────────────────

def chart_learning_curve_comparison(output_dir: Path):
    """Plot all stages' learning curves on one chart."""
    if not HAS_MPL or not HAS_TB:
        return

    stages = ["movement", "dummy", "scripted"]
    fig, ax = plt.subplots(figsize=(10, 5))
    any_data = False

    for stage in stages:
        tb_data = load_tb_data(stage)
        tag = "rollout/ep_rew_mean"
        if tag not in tb_data:
            continue
        steps, values = zip(*tb_data[tag])
        ax.plot(steps, values, color=STAGE_COLORS.get(stage, GRAY),
                linewidth=1.5, label=stage.capitalize(), alpha=0.8)
        any_data = True

    if not any_data:
        print("  No learning curve data available")
        return

    ax.set_xlabel("Timestep")
    ax.set_ylabel("Mean Episode Reward")
    ax.set_title("Learning Curves Across Training Stages")
    ax.legend()
    ax.grid(True, alpha=0.3)

    out_path = output_dir / "learning_curves_comparison.png"
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Chart: {out_path}")


# ── Main entry point ───────────────────────────────────────────────

def generate_all_for_checkpoint(checkpoint_name: str):
    """Generate all charts for a single checkpoint."""
    output_dir = CHARTS_DIR / checkpoint_name
    output_dir.mkdir(exist_ok=True)

    print(f"\nGenerating charts for: {checkpoint_name}")
    chart_training_curves(checkpoint_name, output_dir)
    chart_eval_summary(checkpoint_name, output_dir)


def generate_comparison_charts():
    """Generate comparison charts across all checkpoints."""
    all_metrics = load_all_metrics()
    if not all_metrics:
        print("No metrics found — run evaluate first")
        return

    # Determine the checkpoint ordering by their natural progression
    stage_order = ["movement_v1", "dummy_v1", "basic_v1"]
    available = [n for n in stage_order if n in all_metrics]
    # Add any others not in the main sequence
    available += [n for n in sorted(all_metrics) if n not in stage_order]

    if not available:
        return

    output_dir = CHARTS_DIR / "_progress"
    output_dir.mkdir(exist_ok=True)

    print(f"\nGenerating progress comparison: {available}")
    chart_progress_comparison(available, output_dir)
    chart_learning_curve_comparison(output_dir)


def main():
    parser = argparse.ArgumentParser(description="Generate charts for boxing RL training")
    parser.add_argument("--checkpoint", type=str, help="Generate charts for a specific checkpoint")
    parser.add_argument("--all", action="store_true", help="Generate charts for all checkpoints with metrics")
    parser.add_argument("--compare", action="store_true", help="Generate only the progress comparison charts")
    args = parser.parse_args()

    if not HAS_MPL:
        print("ERROR: matplotlib is required for chart generation.")
        print("  pip install matplotlib  or  uv sync")
        sys.exit(1)

    if args.checkpoint:
        generate_all_for_checkpoint(args.checkpoint)
    elif args.compare:
        generate_comparison_charts()
    elif args.all:
        all_metrics = load_all_metrics()
        for name in sorted(all_metrics):
            generate_all_for_checkpoint(name)
        generate_comparison_charts()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
