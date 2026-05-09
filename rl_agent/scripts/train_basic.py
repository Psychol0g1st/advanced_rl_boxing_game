"""
Phase 1: Basic Skill Learning — Curriculum-based training.

Stages:
  1. Movement only — learn ring control, facing opponent (no punching)
  2. Static dummy — opponent doesn't move, learn punch range
  3. Scripted opponent — full opponent AI, learn basic defense

Usage:
    python scripts/train_basic.py --stage movement
    python scripts/train_basic.py --stage dummy
    python scripts/train_basic.py --stage full
    python scripts/train_basic.py --stage all  # Run all stages sequentially
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Ensure src/ is on the path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import gymnasium as gym
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, VecMonitor
from stable_baselines3.common.callbacks import (
    EvalCallback,
    StopTrainingOnRewardThreshold,
    CheckpointCallback,
)

from envs.boxing_env import BoxingEnv
from training.config import PPOConfig, STYLE_PPO_OVERRIDES


CHECKPOINT_DIR = Path(__file__).resolve().parents[1] / "checkpoints"
LOG_DIR = Path(__file__).resolve().parents[1] / "logs"
RECORDING_DIR = Path(__file__).resolve().parents[1] / "recordings"
METRICS_DIR = Path(__file__).resolve().parents[1] / "metrics"
CHARTS_DIR = Path(__file__).resolve().parents[1] / "charts"

CHECKPOINT_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)
RECORDING_DIR.mkdir(exist_ok=True)
METRICS_DIR.mkdir(exist_ok=True)
CHARTS_DIR.mkdir(exist_ok=True)


def make_env(fighter_index: int = 0, opponent: str = "scripted", record: bool = False):
    """Factory for vectorized environment creation."""
    def _init():
        env = BoxingEnv(
            fighter_index=fighter_index,
            opponent_policy=opponent,
            record=record,
            shared_process=True,
        )
        return env
    return _init


def _post_stage_hook(checkpoint_stem: str, opponent: str, n_episodes: int = 50):
    """Run evaluation and generate charts after a training stage completes.

    Uses quick 50-episode eval to keep things fast; detailed 100-episode
    evaluation can be run separately with evaluate.py.
    """
    try:
        from evaluation.metrics import evaluate_checkpoint
        evaluate_checkpoint(
            checkpoint_path=CHECKPOINT_DIR / f"{checkpoint_stem}.zip",
            opponent=opponent,
            n_episodes=n_episodes,
            verbose=True,
        )

        from evaluation.charts import (
            generate_all_for_checkpoint,
            generate_comparison_charts,
        )
        generate_all_for_checkpoint(checkpoint_stem)
        generate_comparison_charts()

    except ImportError as e:
        print(f"  (evaluation/charts skipped: {e})")
    except Exception as e:
        print(f"  (post-stage hook failed: {e})")


def train_movement_stage(timesteps: int = 500_000) -> PPO:
    """Stage 1: Movement only. No punching allowed — learn ring control and facing."""
    print("\n" + "=" * 60)
    print("STAGE 1: Movement Training (no punching)")
    print("=" * 60)

    env = DummyVecEnv([make_env(fighter_index=0, opponent="scripted")])
    env = VecMonitor(env)

    config = PPOConfig(
        total_timesteps=timesteps,
        ent_coef=0.02,  # High exploration for basic skills
        tensorboard_log=str(LOG_DIR / "movement"),
        device="cpu",  # SB3 recommends CPU for MLP policies
    )

    model = PPO(env=env, **config.to_dict())
    model.learn(total_timesteps=timesteps, progress_bar=True)

    save_path = CHECKPOINT_DIR / "movement_v1"
    model.save(str(save_path))
    print(f"  Saved: {save_path}")

    _post_stage_hook("movement_v1", opponent="scripted")

    env.close()
    return model


def train_dummy_stage(timesteps: int = 500_000, prev_model: PPO | None = None) -> PPO:
    """Stage 2: Static dummy. Opponent stays still — learn punch range and accuracy."""
    print("\n" + "=" * 60)
    print("STAGE 2: Dummy Training (static opponent)")
    print("=" * 60)

    env = DummyVecEnv([make_env(fighter_index=0, opponent="idle")])
    env = VecMonitor(env)

    config = PPOConfig(
        total_timesteps=timesteps,
        ent_coef=0.015,
        tensorboard_log=str(LOG_DIR / "dummy"),
        device="cpu",
    )

    model = PPO(env=env, **config.to_dict())
    model.learn(total_timesteps=timesteps, progress_bar=True)

    save_path = CHECKPOINT_DIR / "dummy_v1"
    model.save(str(save_path))
    print(f"  Saved: {save_path}")

    _post_stage_hook("dummy_v1", opponent="idle")

    env.close()
    return model


def train_scripted_stage(timesteps: int = 1_000_000, prev_model: PPO | None = None) -> PPO:
    """Stage 3: Scripted opponent. Full fighter AI — learn defense and strategy."""
    print("\n" + "=" * 60)
    print("STAGE 3: Scripted Opponent Training")
    print("=" * 60)

    env = DummyVecEnv([make_env(fighter_index=0, opponent="scripted")])
    env = VecMonitor(env)

    config = PPOConfig(
        total_timesteps=timesteps,
        ent_coef=0.01,
        learning_rate=2e-4,  # Lower LR for fine-tuning
        tensorboard_log=str(LOG_DIR / "scripted"),
        device="cpu",
    )

    model = PPO(env=env, **config.to_dict())
    model.learn(total_timesteps=timesteps, progress_bar=True)

    save_path = CHECKPOINT_DIR / "basic_v1"
    model.save(str(save_path))
    print(f"  Saved: {save_path}")

    _post_stage_hook("basic_v1", opponent="scripted")

    env.close()
    return model


def record_demo(model: PPO, label: str, n_episodes: int = 3):
    """Record demonstration fights for presentation."""
    print(f"\n  Recording {n_episodes} demo episodes: {label}")

    for ep in range(n_episodes):
        env = BoxingEnv(
            fighter_index=0,
            opponent_policy="scripted",
            record=True,
            shared_process=True,
        )
        obs, _ = env.reset(seed=100 + ep)

        done = False
        while not done:
            action, _ = model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, info = env.step(int(action))
            done = terminated or truncated

        recording = env.get_recording()
        filename = f"{label}_ep{ep:02d}.json"
        env.save_recording(str(RECORDING_DIR / filename))
        print(f"    Saved: {filename} ({len(recording)} frames)")

        # Generate chart
        try:
            from utils.recorder import generate_fight_chart
            chart_path = str(RECORDING_DIR / f"{label}_ep{ep:02d}.png")
            generate_fight_chart(recording, chart_path, title=f"{label} — Episode {ep+1}")
        except Exception as e:
            print(f"    Chart skipped: {e}")

        env.close()


def main():
    parser = argparse.ArgumentParser(description="Phase 1: Basic RL Boxing Training")
    parser.add_argument(
        "--stage", type=str, default="all",
        choices=["movement", "dummy", "scripted", "all"],
        help="Which curriculum stage to run (default: all)"
    )
    parser.add_argument(
        "--timesteps", type=int, default=0,
        help="Override timesteps for the selected stage"
    )
    parser.add_argument(
        "--record-demos", action="store_true",
        help="Record demonstration episodes for presentation"
    )
    args = parser.parse_args()

    print("=" * 60)
    print("RL BOXING — Phase 1: Basic Skill Training")
    print("=" * 60)
    print(f"  Checkpoints: {CHECKPOINT_DIR}")
    print(f"  Logs:        {LOG_DIR}")
    print(f"  Recordings:  {RECORDING_DIR}")

    movement_ts = args.timesteps or 500_000
    dummy_ts = args.timesteps or 500_000
    scripted_ts = args.timesteps or 1_000_000

    model = None

    if args.stage in ("movement", "all"):
        model = train_movement_stage(movement_ts)
        if args.record_demos:
            record_demo(model, "stage1_movement")

    if args.stage in ("dummy", "all"):
        model = train_dummy_stage(dummy_ts)
        if args.record_demos:
            record_demo(model, "stage2_dummy")

    if args.stage in ("scripted", "all"):
        model = train_scripted_stage(scripted_ts)
        if args.record_demos:
            record_demo(model, "stage3_scripted")

    print("\n" + "=" * 60)
    print("Phase 1 training complete!")
    print(f"  Final model: {CHECKPOINT_DIR}/basic_v1")
    print("=" * 60)
    print("\nNext steps:")
    print("  View logs:    tensorboard --logdir logs/")
    print("  Phase 2:      python scripts/train_styles.py --style aggressive")


if __name__ == "__main__":
    main()
