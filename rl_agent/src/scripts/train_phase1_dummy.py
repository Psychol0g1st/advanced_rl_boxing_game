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
import multiprocessing
import sys
from pathlib import Path

import torch
import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv
from stable_baselines3.common.callbacks import CheckpointCallback
from stable_baselines3.common.monitor import Monitor

# Ensure project src is on path when run directly
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from envs.boxing_env import BoxingEnv
from rewards.phase1 import make_reward
from evaluation.reporting import generate_report


def make_env(reward_fn, fighter_index: int = 0, opponent: str = "scripted"):
    """Factory for a single monitored BoxingEnv."""
    def _init():
        env = BoxingEnv(
            fighter_index=fighter_index,
            opponent_policy=opponent,
            opponent_health_mult=1.0,
            reward_fn=reward_fn,
            record=False,
            shared_process=True,  # Share one TS subprocess across envs
        )
        return Monitor(env)
    return _init


def main():
    parser = argparse.ArgumentParser(description="Phase 1 — Dummy Training")
    parser.add_argument("--timesteps", type=int, default=1_000_000, help="Total training timesteps")
    parser.add_argument("--n-envs", type=int, default=None,
                        help="Number of parallel envs (default: auto-detect from CPU count)")
    parser.add_argument("--device", type=str, default="cpu", help="PyTorch device: cpu | cuda")
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--n-steps", type=int, default=2048)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--gamma", type=float, default=0.99)
    parser.add_argument("--ent-coef", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--eval-episodes", type=int, default=50, help="Episodes for final evaluation")
    parser.add_argument("--save-freq", type=int, default=50_000, help="Checkpoint save frequency")
    args = parser.parse_args()

    # ── CPU-only guard ─────────────────────────────────────────────
    if args.device != "cpu":
        print(f"WARNING: --device={args.device} requested but project is CPU-only. Forcing cpu.")
        args.device = "cpu"

    # ── Thread & process tuning ──────────────────────────────────────────
    n_cpu = multiprocessing.cpu_count()
    torch_threads = min(4, n_cpu)
    torch.set_num_threads(torch_threads)

    # Auto-detect n_envs if not specified
    if args.n_envs is None:
        args.n_envs = max(4, min(n_cpu - 2, 16))
        print(f"[Phase 1] Auto-detected {n_cpu} CPUs → {args.n_envs} envs")

    print(f"[Phase 1] Device: {args.device} | torch threads: {torch_threads} | envs: {args.n_envs}")

    # ── Paths ──────────────────────────────────────────────────────
    checkpoints_dir = Path("checkpoints")
    checkpoints_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = Path("logs") / "dummy"
    logs_dir.mkdir(parents=True, exist_ok=True)

    # ── Reward shaping ─────────────────────────────────────────────
    reward_fn = make_reward(fighter_index=0)

    # ── VecEnv ─────────────────────────────────────────────────────
    use_subproc = args.n_envs >= 4
    if use_subproc:
        env = SubprocVecEnv([make_env(reward_fn, fighter_index=0) for _ in range(args.n_envs)])
        print(f"[Phase 1] VecEnv: SubprocVecEnv ({args.n_envs} parallel processes)")
    else:
        env = DummyVecEnv([make_env(reward_fn, fighter_index=0) for _ in range(args.n_envs)])
        print(f"[Phase 1] VecEnv: DummyVecEnv ({args.n_envs} sequential envs)")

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
