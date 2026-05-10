"""
Phase 2: Style-Specific Training — Teach distinct fighting archetypes.

Each style has its own reward function weights and PPO hyperparameters.
Training warm-starts from the Phase 1 `basic_v1` model.

Styles:
  - aggressive:  2× damage reward, tolerates trading, stays close
  - counter:     Bonus for counter-hits, avoids trades, precision focus
  - defensive:   3× damage penalty, strong ring control, avoids getting hit
  - balanced:    Base weights, well-rounded fighter

Usage:
    python scripts/train_styles.py --style aggressive
    python scripts/train_styles.py --style all  # Train all 4 styles sequentially
    python scripts/train_styles.py --style aggressive --opponent-health-mult 3.0
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import gymnasium as gym
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, VecMonitor

from envs.boxing_env import BoxingEnv
from rewards.base import compute_reward, STYLE_WEIGHTS
from training.config import PPOConfig, STYLE_PPO_OVERRIDES


CHECKPOINT_DIR = Path(__file__).resolve().parents[1] / "checkpoints"
LOG_DIR = Path(__file__).resolve().parents[1] / "logs"
RECORDING_DIR = Path(__file__).resolve().parents[1] / "recordings"

CHECKPOINT_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)
RECORDING_DIR.mkdir(exist_ok=True)

BASIC_MODEL = CHECKPOINT_DIR / "basic_v1.zip"


class StyleBoxingEnv(gym.Wrapper):
    """BoxingEnv wrapper that computes style-specific rewards in Python.

    Overrides the reward from the TS simulator with style-shaped rewards
    computed from the observation and step info.
    """

    def __init__(self, env: BoxingEnv, style: str):
        super().__init__(env)
        self.style = style
        self.weights = STYLE_WEIGHTS.get(style, STYLE_WEIGHTS["base"])

    def step(self, action):
        obs, reward, terminated, truncated, info = self.env.step(action)

        # Compute style-specific reward
        shaped_reward = compute_reward(obs, info, weights=self.weights)

        # Terminal bonuses (applied ONCE at episode end)
        if terminated:
            winner = info.get("winner")
            if winner is not None and winner == self.env.fighter_index:
                shaped_reward += self.weights.get("win_bonus", 10.0)
            elif winner is not None:
                shaped_reward += self.weights.get("loss_penalty", -10.0)

        return obs, shaped_reward, terminated, truncated, info


def make_env(
    fighter_index: int = 0,
    opponent: str = "scripted",
    style: str = "base",
    opponent_health_mult: float = 1.0,
):
    """Factory for vectorized environment creation."""
    def _init():
        env = BoxingEnv(
            fighter_index=fighter_index,
            opponent_policy=opponent,
            shared_process=False,  # Fresh process to pick up code changes
            opponent_health_mult=opponent_health_mult,
        )
        return StyleBoxingEnv(env, style)
    return _init


def train_style(
    style: str,
    timesteps: int = 1_000_000,
    opponent_health_mult: float = 1.0,
) -> PPO:
    """Train a single fighting style, warm-starting from basic_v1."""
    print("\n" + "=" * 60)
    print(f"PHASE 2: {style.upper()} Style Training")
    print("=" * 60)

    weights = STYLE_WEIGHTS.get(style, STYLE_WEIGHTS["base"])
    print(f"  Reward weights:")
    for k, v in weights.items():
        if v != STYLE_WEIGHTS["base"].get(k):
            print(f"    {k}: {v} (base: {STYLE_WEIGHTS['base'].get(k)})")
    print(f"  Timesteps: {timesteps:,}")
    print(f"  Opponent health mult: {opponent_health_mult}")
    print(f"  Warm-start: {BASIC_MODEL}")

    if not BASIC_MODEL.exists():
        raise FileNotFoundError(
            f"Basic model not found at {BASIC_MODEL}. "
            "Run Phase 1 training first: python scripts/train_basic.py --stage all"
        )

    print(f"\n  Loading basic model...")
    model = PPO.load(str(BASIC_MODEL))

    # Apply style-specific PPO overrides
    overrides = STYLE_PPO_OVERRIDES.get(style, {})
    if overrides:
        print(f"  PPO overrides: {overrides}")
        for key, value in overrides.items():
            setattr(model, key, value)
        if "learning_rate" in overrides:
            model.lr_schedule = lambda _: overrides["learning_rate"]

    # Re-create environment with style wrapper
    env = DummyVecEnv([make_env(
        fighter_index=0,
        opponent="scripted",
        style=style,
        opponent_health_mult=opponent_health_mult,
    )])
    env = VecMonitor(env)

    model.set_env(env)

    print(f"\n  Training {style} style ({timesteps:,} steps)...")
    model.learn(total_timesteps=timesteps, progress_bar=True)

    save_path = CHECKPOINT_DIR / f"{style}_v1"
    model.save(str(save_path))
    print(f"  Saved: {save_path}")

    env.close()
    return model


def record_style_demo(model: PPO, style: str, n_episodes: int = 3):
    """Record demonstration fights for a trained style."""
    print(f"\n  Recording {n_episodes} demo episodes: {style}")

    for ep in range(n_episodes):
        env = BoxingEnv(
            fighter_index=0,
            opponent_policy="scripted",
            record=True,
            shared_process=False,
        )
        obs, _ = env.reset(seed=300 + ep)

        done = False
        while not done:
            action, _ = model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, info = env.step(int(action))
            done = terminated or truncated

        recording = env.get_recording()
        filename = f"phase2_{style}_ep{ep:02d}.json"
        env.save_recording(str(RECORDING_DIR / filename))
        print(f"    Saved: {filename} ({len(recording)} frames, winner={info.get('winner')})")

        try:
            from utils.recorder import generate_fight_chart
            chart_path = str(RECORDING_DIR / f"phase2_{style}_ep{ep:02d}.png")
            generate_fight_chart(recording, chart_path, title=f"Phase 2 {style.title()} — Ep {ep+1}")
        except Exception as e:
            print(f"    Chart skipped: {e}")

        env.close()


def main():
    parser = argparse.ArgumentParser(description="Phase 2: Style-Specific RL Boxing Training")
    parser.add_argument(
        "--style", type=str, default="all",
        choices=["aggressive", "counter", "defensive", "balanced", "all"],
        help="Which fighting style to train (default: all)"
    )
    parser.add_argument(
        "--timesteps", type=int, default=0,
        help="Override timesteps (default: 1M per style)"
    )
    parser.add_argument(
        "--record-demos", action="store_true",
        help="Record demonstration episodes for presentation"
    )
    parser.add_argument(
        "--opponent-health-mult", type=float, default=1.0,
        help="Multiplier for opponent health (default: 1.0). 2.0 = double health = longer fights."
    )
    args = parser.parse_args()

    print("=" * 60)
    print("RL BOXING — Phase 2: Style-Specific Training")
    print("=" * 60)
    print(f"  Checkpoints: {CHECKPOINT_DIR}")
    print(f"  Logs:        {LOG_DIR}")
    print(f"  Recordings:  {RECORDING_DIR}")
    print(f"  Warm-start:  {BASIC_MODEL}")

    if not BASIC_MODEL.exists():
        print(f"\n  ERROR: Basic model not found at {BASIC_MODEL}")
        print("  Run Phase 1 training first:")
        print("    python scripts/train_basic.py --stage all")
        sys.exit(1)

    timesteps = args.timesteps or 1_000_000
    styles = [args.style] if args.style != "all" else ["aggressive", "counter", "defensive", "balanced"]
    health_mult = args.opponent_health_mult

    for style in styles:
        model = train_style(style, timesteps, opponent_health_mult=health_mult)
        if args.record_demos:
            record_style_demo(model, style, n_episodes=3)

    print("\n" + "=" * 60)
    print("Phase 2 training complete!")
    print(f"  Trained styles: {', '.join(styles)}")
    print("=" * 60)
    print("\nNext steps:")
    print("  Evaluate:    python scripts/evaluate_all.py")
    print("  Replay:      Open recordings in replay viewer")
    print("  Phase 3:     python scripts/train_league.py")


if __name__ == "__main__":
    main()
