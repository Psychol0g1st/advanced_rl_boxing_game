"""
Evaluation metrics runner for boxing RL checkpoints.

Runs N evaluation episodes against the training opponent type and collects
structured metrics. Saves results as JSON per checkpoint for chart generation.

Usage:
    python -m evaluation.metrics --checkpoint checkpoints/movement_v1 --opponent scripted --episodes 100
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

# Ensure src/ is on the path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stable_baselines3 import PPO
from envs.boxing_env import BoxingEnv


METRICS_DIR = Path(__file__).resolve().parents[2] / "metrics"
CHARTS_DIR = Path(__file__).resolve().parents[2] / "charts"

METRICS_DIR.mkdir(exist_ok=True)
CHARTS_DIR.mkdir(exist_ok=True)


def evaluate_checkpoint(
    checkpoint_path: str | Path,
    opponent: str = "scripted",
    n_episodes: int = 100,
    deterministic: bool = True,
    seed_base: int = 0,
    verbose: bool = True,
) -> dict[str, Any]:
    """Run evaluation episodes and return aggregate metrics.

    Args:
        checkpoint_path: Path to the saved PPO model (.zip).
        opponent: Opponent policy type ("scripted", "idle", "random").
        n_episodes: Number of evaluation episodes.
        deterministic: Use deterministic actions (True for eval).
        seed_base: Base seed (each episode uses seed_base + ep_idx).
        verbose: Print progress.

    Returns:
        Dict with aggregate metrics and per-episode data.
    """
    checkpoint_path = Path(checkpoint_path)
    if not checkpoint_path.exists():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")

    if verbose:
        print(f"  Loading model: {checkpoint_path.name}")
    model = PPO.load(str(checkpoint_path), device="cpu")

    # Collectors
    episodes: list[dict] = []
    wins = 0
    losses = 0
    draws = 0
    total_ticks = 0
    total_reward = 0.0
    total_damage_dealt = 0.0
    total_damage_received = 0.0
    total_head_hits = 0
    total_body_hits = 0
    ring_positions: list[float] = []
    outcomes_by_reason: dict[str, int] = defaultdict(int)
    rewards_per_ep: list[float] = []
    ticks_per_ep: list[int] = []
    damage_dealt_per_ep: list[float] = []
    damage_received_per_ep: list[float] = []

    if verbose:
        print(f"  Running {n_episodes} evaluation episodes vs '{opponent}'...")

    for ep_idx in range(n_episodes):
        env = BoxingEnv(
            fighter_index=0,
            opponent_policy=opponent,
            seed=seed_base + ep_idx,
            record=False,
            shared_process=True,
        )
        obs, _ = env.reset()

        ep_reward = 0.0
        ep_ticks = 0
        ep_ring_positions: list[float] = []
        done = False

        while not done:
            action, _ = model.predict(obs, deterministic=deterministic)
            obs, reward, terminated, truncated, info = env.step(int(action))
            done = terminated or truncated
            ep_reward += reward
            ep_ticks += 1

            # Collect ring position from state
            state = info.get("state", {})
            fighters = state.get("fighters", [])
            if len(fighters) > 0:
                pos = fighters[0].get("position", {})
                ring_dist = np.sqrt(pos.get("x", 0) ** 2 + pos.get("y", 0) ** 2) / 350.0
                ep_ring_positions.append(ring_dist)

        # Final info
        winner = info.get("winner")
        reason = info.get("reason", "unknown")
        damage_dealt = float(info.get("damage_dealt", 0))
        damage_received = float(info.get("damage_received", 0))
        head_hits = int(info.get("head_hits", 0))
        body_hits = int(info.get("body_hits", 0))

        if winner == 0:
            wins += 1
        elif winner == 1:
            losses += 1
        else:
            draws += 1

        outcomes_by_reason[reason] += 1
        total_ticks += ep_ticks
        total_reward += ep_reward
        total_damage_dealt += damage_dealt
        total_damage_received += damage_received
        total_head_hits += head_hits
        total_body_hits += body_hits
        ring_positions.extend(ep_ring_positions)
        rewards_per_ep.append(ep_reward)
        ticks_per_ep.append(ep_ticks)
        damage_dealt_per_ep.append(damage_dealt)
        damage_received_per_ep.append(damage_received)

        episodes.append({
            "episode": ep_idx,
            "winner": winner,
            "reason": reason,
            "ticks": ep_ticks,
            "reward": float(ep_reward),
            "damage_dealt": damage_dealt,
            "damage_received": damage_received,
            "head_hits": head_hits,
            "body_hits": body_hits,
            "avg_ring_position": float(np.mean(ep_ring_positions)) if ep_ring_positions else 0.0,
        })

        if verbose and ep_idx % max(1, n_episodes // 10) == 0:
            print(f"    ep {ep_idx}/{n_episodes} — wins={wins} losses={losses}")

        env.close()

    n = n_episodes
    metrics = {
        "checkpoint": str(checkpoint_path.name),
        "checkpoint_path": str(checkpoint_path),
        "opponent": opponent,
        "n_episodes": n,
        "deterministic": deterministic,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),

        # Win/loss
        "wins": wins,
        "losses": losses,
        "draws": draws,
        "win_rate": wins / n,
        "loss_rate": losses / n,

        # Episode stats
        "avg_ticks": total_ticks / n,
        "median_ticks": float(np.median(ticks_per_ep)),
        "avg_reward": total_reward / n,
        "std_reward": float(np.std(rewards_per_ep)),

        # Combat stats
        "avg_damage_dealt": total_damage_dealt / n,
        "avg_damage_received": total_damage_received / n,
        "damage_ratio": (total_damage_dealt / max(1, total_damage_received)),
        "avg_head_hits": total_head_hits / n,
        "avg_body_hits": total_body_hits / n,
        "total_head_hits": total_head_hits,
        "total_body_hits": total_body_hits,

        # Ring control
        "avg_ring_position": float(np.mean(ring_positions)) if ring_positions else 0.0,
        "time_near_edge": float(np.mean(np.array(ring_positions) > 0.7)) if ring_positions else 0.0,

        # Outcomes
        "outcomes_by_reason": dict(outcomes_by_reason),
        "knockout_rate": sum(
            v for k, v in outcomes_by_reason.items() if "knockout" in k.lower() or "ko" in k.lower()
        ) / n,
        "ring_out_rate": outcomes_by_reason.get("ring_out", 0) / n,

        # Per-episode for detailed analysis
        "episodes": episodes,
    }

    # Save metrics JSON
    checkpoint_name = checkpoint_path.stem  # e.g., "movement_v1"
    metrics_path = METRICS_DIR / f"{checkpoint_name}.json"
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)
    if verbose:
        print(f"  Metrics saved: {metrics_path}")
        print(f"  Win rate: {wins/n:.2%} | Avg reward: {total_reward/n:.2f} | "
              f"Dmg dealt/recv: {total_damage_dealt/n:.1f}/{total_damage_received/n:.1f}")

    return metrics


def main():
    parser = argparse.ArgumentParser(description="Evaluate a boxing RL checkpoint")
    parser.add_argument("--checkpoint", type=str, required=True, help="Path to checkpoint .zip")
    parser.add_argument("--opponent", type=str, default="scripted",
                        choices=["scripted", "idle", "random"])
    parser.add_argument("--episodes", type=int, default=100, help="Number of eval episodes")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    evaluate_checkpoint(
        checkpoint_path=args.checkpoint,
        opponent=args.opponent,
        n_episodes=args.episodes,
        seed_base=args.seed,
    )


if __name__ == "__main__":
    main()
