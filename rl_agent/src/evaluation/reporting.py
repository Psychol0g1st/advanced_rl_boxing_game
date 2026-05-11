"""
Evaluation reporting and chart generation for training checkpoints.

After training, load the final checkpoint, run N evaluation episodes,
and generate:
  - metrics JSON  (reports/{phase}_metrics.json)
  - charts PNG    (reports/{phase}_report.png)
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from stable_baselines3 import PPO
from stable_baselines3.common.monitor import Monitor

from envs.boxing_env import BoxingEnv


def evaluate_checkpoint(
    checkpoint_path: str | Path,
    n_eval_episodes: int = 50,
    opponent_policy: str = "idle",
    fighter_index: int = 0,
    device: str = "cpu",
    seed_offset: int = 10_000,
) -> dict[str, Any]:
    """Run deterministic evaluation on a saved PPO checkpoint.

    Returns a dict with win rates, KO rates, damage, episode lengths, etc.
    """
    checkpoint_path = Path(checkpoint_path)
    if not checkpoint_path.exists():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")

    model = PPO.load(checkpoint_path, device=device)

    env = BoxingEnv(
        fighter_index=fighter_index,
        opponent_policy=opponent_policy,
        shared_process=False,
    )

    wins = 0
    losses = 0
    kos = 0
    ringouts = 0
    timeouts = 0
    episode_lengths: list[int] = []
    damages: list[float] = []
    distances: list[float] = []
    rewards: list[float] = []
    head_hits_total: list[int] = []

    for ep in range(n_eval_episodes):
        obs, info = env.reset(seed=seed_offset + ep)
        done = False
        ep_reward = 0.0
        ep_damage = 0.0
        ep_head_hits = 0

        while not done:
            action, _ = model.predict(obs, deterministic=True)
            obs, reward, done, truncated, info = env.step(int(action))
            ep_reward += reward
            ep_damage += info.get("damage_dealt", 0.0)
            ep_head_hits += int(info.get("head_hits", 0))

        episode_lengths.append(info["tick"])
        damages.append(ep_damage)
        rewards.append(ep_reward)
        head_hits_total.append(ep_head_hits)

        # Distance to opponent at episode end (approximate from obs)
        # obs[5] = dist / (2*ringRadius)  → dist = obs[5]*700
        distances.append(float(obs[5]) * 700.0)

        winner = info.get("winner")
        reason = info.get("reason")
        if winner == fighter_index:
            wins += 1
            if reason in ("head_ko", "body_ko"):
                kos += 1
            elif reason == "ring_out":
                ringouts += 1
            elif reason == "timeout":
                timeouts += 1
        else:
            losses += 1

    env.close()

    metrics = {
        "checkpoint": str(checkpoint_path),
        "n_eval_episodes": n_eval_episodes,
        "win_rate": round(wins / n_eval_episodes, 3),
        "loss_rate": round(losses / n_eval_episodes, 3),
        "ko_rate": round(kos / n_eval_episodes, 3),
        "ringout_rate": round(ringouts / n_eval_episodes, 3),
        "timeout_rate": round(timeouts / n_eval_episodes, 3),
        "avg_episode_length": round(float(np.mean(episode_lengths)), 1),
        "median_episode_length": round(float(np.median(episode_lengths)), 1),
        "avg_damage": round(float(np.mean(damages)), 2),
        "avg_head_hits": round(float(np.mean(head_hits_total)), 2),
        "avg_reward": round(float(np.mean(rewards)), 3),
        "avg_final_distance": round(float(np.mean(distances)), 1),
    }
    return metrics


def generate_report(
    phase_name: str,
    checkpoint_path: str | Path,
    opponent_policy: str = "idle",
    n_eval_episodes: int = 50,
    device: str = "cpu",
) -> dict[str, Any]:
    """Evaluate a checkpoint and generate JSON metrics + PNG charts."""
    print(f"[Report] Evaluating {checkpoint_path} over {n_eval_episodes} episodes ...")
    t0 = time.time()

    metrics = evaluate_checkpoint(
        checkpoint_path=checkpoint_path,
        n_eval_episodes=n_eval_episodes,
        opponent_policy=opponent_policy,
        device=device,
    )

    reports_dir = Path("reports")
    reports_dir.mkdir(parents=True, exist_ok=True)

    # JSON metrics
    json_path = reports_dir / f"{phase_name}_metrics.json"
    with open(json_path, "w") as f:
        json.dump(metrics, f, indent=2)

    # Charts
    fig, axes = plt.subplots(2, 3, figsize=(15, 10))

    # 1) Win / Loss breakdown
    axes[0, 0].bar(
        ["Win", "Loss"],
        [metrics["win_rate"] * n_eval_episodes, metrics["loss_rate"] * n_eval_episodes],
        color=["#22c55e", "#ef4444"],
    )
    axes[0, 0].set_title("Win / Loss Count")
    axes[0, 0].set_ylabel("Episodes")

    # 2) Win method breakdown (of wins only)
    win_methods = [metrics["ko_rate"], metrics["ringout_rate"], metrics["timeout_rate"]]
    total_wins = metrics["win_rate"] * n_eval_episodes
    if total_wins > 0:
        win_counts = [
            metrics["ko_rate"] * n_eval_episodes,
            metrics["ringout_rate"] * n_eval_episodes,
            metrics["timeout_rate"] * n_eval_episodes,
        ]
    else:
        win_counts = [0, 0, 0]
    axes[0, 1].bar(["KO", "Ring-out", "Timeout"], win_counts, color=["#f59e0b", "#3b82f6", "#8b5cf6"])
    axes[0, 1].set_title("Win Methods")
    axes[0, 1].set_ylabel("Episodes")

    # 3) Episode length distribution
    # We don't have raw lengths in metrics, so we skip the histogram and show a text panel
    axes[0, 2].axis("off")
    text = (
        f"Avg Length: {metrics['avg_episode_length']} ticks\n"
        f"Median:      {metrics['median_episode_length']} ticks\n"
        f"Avg Damage:  {metrics['avg_damage']:.1f}\n"
        f"Avg Reward:  {metrics['avg_reward']:.3f}\n"
        f"Avg Head Hits: {metrics['avg_head_hits']:.1f}\n"
        f"Avg Final Dist: {metrics['avg_final_distance']:.1f}"
    )
    axes[0, 2].text(0.1, 0.5, text, fontsize=12, family="monospace", va="center")
    axes[0, 2].set_title("Summary Statistics")

    # 4-6) Placeholder subplots (we can extend later)
    axes[1, 0].axis("off")
    axes[1, 1].axis("off")
    axes[1, 2].axis("off")

    plt.suptitle(f"{phase_name.upper()} Evaluation Report  —  {checkpoint_path.name}", fontsize=14)
    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    png_path = reports_dir / f"{phase_name}_report.png"
    plt.savefig(png_path, dpi=150)
    plt.close()

    elapsed = round(time.time() - t0, 1)
    print(f"[Report] Done in {elapsed}s → {png_path}  |  {json_path}")
    print(f"[Report] Metrics: {metrics}")

    return metrics
