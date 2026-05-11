"""
Phase 1 — Dummy Training Script

Teaches the agent fundamental punching skills against a stationary dummy.

Usage:
    cd rl_agent
    uv run python -m src.scripts.train_phase1_dummy
    # or after `pip install -e .`:
    train-phase1

Checkpoints saved to:  checkpoints/dummy_v1.zip
TensorBoard logs:      logs/dummy/
Evaluation report:       reports/phase1_report.png + phase1_metrics.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import torch
import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv
from stable_baselines3.common.callbacks import CheckpointCallback
from stable_baselines3.common.monitor import Monitor

# Ensure project src is on path when run directly
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from envs.boxing_env import BoxingEnv
from rewards.phase1 import make_reward
from evaluation.reporting import generate_report


def make_env(reward_fn, fighter_index: int = 0, shared_process: bool = False):
    """Factory for a single monitored BoxingEnv."""
    def _init():
        env = BoxingEnv(
            fighter_index=fighter_index,
            opponent_policy="idle",
            opponent_health_mult=1.0,
            reward_fn=reward_fn,
            record=False,
            shared_process=shared_process,
        )
        env = Monitor(env)
        return env
    return _init


def main():
    parser = argparse.ArgumentParser(description="Phase 1 — Dummy Training")
    parser.add_argument("--timesteps", type=int, default=500_000, help="Total training timesteps")
    parser.add_argument("--n-envs", type=int, default=4, help="Number of parallel envs (DummyVecEnv)")
    parser.add_argument("--device", type=str, default="cpu", help="PyTorch device: cpu | cuda")
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--n-steps", type=int, default=2048)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--gamma", type=float, default=0.99)
    parser.add_argument("--ent-coef", type=float, default=0.02)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--eval-episodes", type=int, default=50, help="Episodes for final evaluation")
    parser.add_argument("--save-freq", type=int, default=50_000, help="Checkpoint save frequency")
    args = parser.parse_args()

    # ── CPU-only guard ─────────────────────────────────────────────
    if args.device != "cpu":
        print(f"WARNING: --device={args.device} requested but project is CPU-only. Forcing cpu.")
        args.device = "cpu"
    torch.set_num_threads(min(4, torch.get_num_threads()))
    print(f"[Phase 1] Device: {args.device} | Threads: {torch.get_num_threads()}")

    # ── Paths ──────────────────────────────────────────────────────
    checkpoints_dir = Path("checkpoints")
    checkpoints_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = Path("logs") / "dummy"
    logs_dir.mkdir(parents=True, exist_ok=True)

    # ── Reward shaping ─────────────────────────────────────────────
    reward_fn = make_reward(fighter_index=0)

    # ── VecEnv ─────────────────────────────────────────────────────
    env = DummyVecEnv([
        make_env(reward_fn, fighter_index=0, shared_process=False)
        for _ in range(args.n_envs)
    ])

    # ── Model ──────────────────────────────────────────────────────
    model = PPO(
        "MlpPolicy",
        env,
        verbose=1,
        tensorboard_log=str(logs_dir),
        learning_rate=args.learning_rate,
        n_steps=args.n_steps,
        batch_size=args.batch_size,
        gamma=args.gamma,
        ent_coef=args.ent_coef,
        device=args.device,
        policy_kwargs={"net_arch": [256, 256]},
        seed=args.seed,
    )

    # ── Callbacks ────────────────────────────────────────────────
    checkpoint_callback = CheckpointCallback(
        save_freq=max(args.save_freq // args.n_envs, 1),
        save_path=str(checkpoints_dir),
        name_prefix="dummy",
    )

    # ── Train ──────────────────────────────────────────────────────
    print(f"[Phase 1] Starting training: {args.timesteps:,} timesteps ...")
    model.learn(
        total_timesteps=args.timesteps,
        callback=checkpoint_callback,
        progress_bar=True,
    )

    # ── Final save ─────────────────────────────────────────────────
    final_path = checkpoints_dir / "dummy_v1.zip"
    model.save(final_path)
    print(f"[Phase 1] Final model saved: {final_path}")

    env.close()

    # ── Evaluation & Report ────────────────────────────────────────
    print("[Phase 1] Generating evaluation report ...")
    generate_report(
        phase_name="phase1",
        checkpoint_path=final_path,
        opponent_policy="idle",
        n_eval_episodes=args.eval_episodes,
        device=args.device,
    )

    print("[Phase 1] Done.")


if __name__ == "__main__":
    main()
