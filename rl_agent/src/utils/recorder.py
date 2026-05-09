"""
Recording and snapshot utilities for presentation and debugging.

Generates:
  - JSON fight recordings (per-frame FightState)
  - Fight summary statistics
  - PNG visualizations (via matplotlib)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np


class FightRecorder:
    """Collects and saves fight recordings for presentation/analysis."""

    def __init__(self, output_dir: str = "recordings"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._episodes: list[dict] = []

    def add_episode(self, recording: list[dict], label: str, metadata: dict | None = None):
        """Add a completed episode recording.

        Args:
            recording: List of per-frame FightState dicts from BoxingEnv.get_recording().
            label: Human-readable label (e.g., "random_vs_scripted_001").
            metadata: Extra info to save alongside (e.g., {"style": "aggressive"}).
        """
        self._episodes.append({
            "label": label,
            "metadata": metadata or {},
            "frame_count": len(recording),
            "frames": recording,
        })

    def save_all(self, prefix: str = "batch"):
        """Save all collected episodes to JSON files."""
        manifest = []
        for ep in self._episodes:
            filename = f"{prefix}_{ep['label']}.json"
            filepath = self.output_dir / filename
            with open(filepath, "w") as f:
                json.dump(ep, f, indent=2)
            manifest.append({
                "label": ep["label"],
                "file": filename,
                "frame_count": ep["frame_count"],
                "metadata": ep["metadata"],
            })

        manifest_path = self.output_dir / f"{prefix}_manifest.json"
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2)

        return manifest_path

    def save_single(self, recording: list[dict], filename: str, metadata: dict | None = None):
        """Save a single recording directly to a JSON file."""
        filepath = self.output_dir / filename
        os.makedirs(filepath.parent, exist_ok=True)
        with open(filepath, "w") as f:
            json.dump({
                "metadata": metadata or {},
                "frame_count": len(recording),
                "frames": recording,
            }, f, indent=2)
        return filepath


def summarize_episode(frames: list[dict], fighter_index: int = 0) -> dict:
    """Extract summary statistics from a fight recording.

    Args:
        frames: List of FightState frames.
        fighter_index: 0 (blue) or 1 (red) — which fighter to analyze.

    Returns:
        Dict with summary statistics.
    """
    if not frames:
        return {}

    last_frame = frames[-1]
    fighters = last_frame.get("fighters", [])
    winner = last_frame.get("winner")
    reason = last_frame.get("reason", "unknown")

    # Per-frame metrics
    distances = []
    ring_positions = []
    for frame in frames:
        f = frame.get("fighters", [])
        if len(f) < 2:
            continue
        pos0 = f[0].get("position", {})
        pos1 = f[1].get("position", {})
        dx = pos0.get("x", 0) - pos1.get("x", 0)
        dy = pos0.get("y", 0) - pos1.get("y", 0)
        distances.append(np.sqrt(dx**2 + dy**2))

        # Ring position (distance from center)
        pos = f[fighter_index].get("position", {})
        ring_dist = np.sqrt(pos.get("x", 0)**2 + pos.get("y", 0)**2)
        ring_positions.append(ring_dist / 350)  # ringRadius

    return {
        "winner": winner,
        "reason": reason,
        "fighter_won": winner == fighter_index,
        "total_frames": len(frames),
        "avg_distance": float(np.mean(distances)) if distances else 0,
        "min_distance": float(np.min(distances)) if distances else 0,
        "max_distance": float(np.max(distances)) if distances else 0,
        "avg_ring_position": float(np.mean(ring_positions)) if ring_positions else 0,
        "time_near_edge": float(np.mean(np.array(ring_positions) > 0.7)) if ring_positions else 0,
    }


def generate_fight_chart(
    frames: list[dict],
    output_path: str,
    title: str = "Fight Analysis",
):
    """Generate a matplotlib chart showing fight progression.

    Creates a multi-panel chart:
      - Distance between fighters over time
      - Health (head + body) over time for both fighters
      - Ring position over time

    Args:
        frames: List of FightState frames.
        output_path: Where to save the PNG.
        title: Chart title.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not available — skipping chart generation")
        return

    if not frames or len(frames) < 2:
        return

    ticks = list(range(len(frames)))
    distances = []
    blue_head = []
    blue_body = []
    red_head = []
    red_body = []
    blue_ring = []
    red_ring = []

    for frame in frames:
        fighters = frame.get("fighters", [])
        if len(fighters) < 2:
            continue
        b = fighters[0]
        r = fighters[1]

        # Distance
        dx = b["position"]["x"] - r["position"]["x"]
        dy = b["position"]["y"] - r["position"]["y"]
        distances.append(np.sqrt(dx**2 + dy**2))

        # Health
        blue_head.append(b["health"]["headCurrent"])
        blue_body.append(b["health"]["bodyCurrent"])
        red_head.append(r["health"]["headCurrent"])
        red_body.append(r["health"]["bodyCurrent"])

        # Ring position
        br = np.sqrt(b["position"]["x"]**2 + b["position"]["y"]**2)
        rr = np.sqrt(r["position"]["x"]**2 + r["position"]["y"]**2)
        blue_ring.append(br / 350)
        red_ring.append(rr / 350)

    # Align lengths
    n = min(len(distances), len(ticks))
    ticks = ticks[:n]
    distances = distances[:n]
    blue_head = blue_head[:n]
    blue_body = blue_body[:n]
    red_head = red_head[:n]
    red_body = red_body[:n]
    blue_ring = blue_ring[:n]
    red_ring = red_ring[:n]

    fig, axes = plt.subplots(3, 1, figsize=(12, 10), sharex=True)
    fig.suptitle(title, fontsize=14, fontweight="bold")

    # Distance
    axes[0].plot(ticks, distances, "k-", linewidth=1.5)
    axes[0].set_ylabel("Distance (units)")
    axes[0].set_title("Distance Between Fighters")
    axes[0].grid(True, alpha=0.3)
    axes[0].axhline(y=55, color="orange", linestyle="--", alpha=0.5, label="Body radius")
    axes[0].legend()

    # Health
    axes[1].plot(ticks, blue_head, "#4488ff", linewidth=1.5, label="Blue Head")
    axes[1].plot(ticks, blue_body, "#4488ff", linewidth=1, linestyle="--", alpha=0.6, label="Blue Body")
    axes[1].plot(ticks, red_head, "#ff4444", linewidth=1.5, label="Red Head")
    axes[1].plot(ticks, red_body, "#ff4444", linewidth=1, linestyle="--", alpha=0.6, label="Red Body")
    axes[1].set_ylabel("Health")
    axes[1].set_title("Fighter Health Over Time")
    axes[1].legend(loc="upper right")
    axes[1].grid(True, alpha=0.3)

    # Ring position
    axes[2].fill_between(ticks, 0, blue_ring, alpha=0.3, color="#4488ff", label="Blue")
    axes[2].fill_between(ticks, 0, red_ring, alpha=0.3, color="#ff4444", label="Red")
    axes[2].axhline(y=1.0, color="red", linestyle="--", alpha=0.5, label="Ring edge")
    axes[2].set_ylabel("Ring Position (0=center)")
    axes[2].set_xlabel("Tick")
    axes[2].set_title("Ring Position Over Time")
    axes[2].legend()
    axes[2].grid(True, alpha=0.3)

    plt.tight_layout()
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Chart saved: {output_path}")
