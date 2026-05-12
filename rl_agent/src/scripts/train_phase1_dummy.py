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


def make_env(reward_fn, fighter_index: int = 0, opponent: str = "scripted", ws_port: int = 0, shared_process: bool = True):
    """Factory for a single monitored BoxingEnv."""
    def _init():
        env = BoxingEnv(
            fighter_index=fighter_index,
            opponent_policy=opponent,
            opponent_health_mult=1.0,
            reward_fn=reward_fn,
            record=False,
            shared_process=shared_process,
            ws_port=ws_port,
        )
        return Monitor(env)
    return _init


def make_envs_for_vecenv(reward_fn, n_envs: int, fighter_index: int = 0,
                         opponent: str = "scripted", ws_port: int = 0,
                         use_subproc: bool = False, max_view: int = 4):
    """Create a list of env factories, assigning ws_port for visualization.

    In DummyVecEnv (--headed): each env gets its own TS subprocess
    (shared_process=False) so each fight can be visualized independently.
    Up to ``max_view`` envs get sequential WS ports.

    In SubprocVecEnv: each worker already has its own subprocess.
    We assign sequential ports (ws_port, ws_port+1, ...) to up to
    ``max_view`` workers, so you can watch multiple parallel training
    envs at once.
    """
    ports_to_show = min(max_view, n_envs) if ws_port > 0 else 0
    return [make_env(reward_fn, fighter_index, opponent,
                    ws_port=(ws_port + i) if i < ports_to_show else 0,
                    shared_process=not bool(ws_port and i < ports_to_show))
            for i in range(n_envs)]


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
    parser.add_argument("--headed", action="store_true",
                        help="Enable headed mode: open WebSocket for real-time training visualization")
    parser.add_argument("--ws-port", type=int, default=8765,
                        help="WebSocket port for headed mode visualization (default: 8765). "
                        "When using multiple envs with --headed, ports are assigned "
                        "sequentially starting from this value (e.g. 8765, 8766, 8767...).")
    parser.add_argument("--no-subproc", action="store_true",
                        help="Force DummyVecEnv even when --headed would normally use SubprocVecEnv. "
                        "Useful for debugging but envs run sequentially.")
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

    # ── Headed mode ────────────────────────────────────────────────
    ws_port = 0
    if args.headed:
        ws_port = args.ws_port
        print(f"[Phase 1] HEADED MODE: visualization enabled")

    # ── VecEnv ─────────────────────────────────────────────────────
    # In headed mode, use SubprocVecEnv for true parallel env execution
    # so each env gets its own process and its own WS visualization.
    # Without --headed, use SubprocVecEnv only for larger batch sizes.
    if args.no_subproc:
        use_subproc = False
    elif args.headed and args.n_envs >= 2:
        use_subproc = True
    else:
        use_subproc = args.n_envs >= 4

    if args.headed:
        n_view = min(4, args.n_envs)
        port_list = ','.join(str(ws_port + i) for i in range(n_view))
        vec_type = "SubprocVecEnv" if use_subproc else "DummyVecEnv"
        print(f"[Phase 1]   {vec_type}: {n_view} env(s) visible at ports {port_list}")
        print(f"[Phase 1]   Open http://localhost:5173/training?port={port_list}")

    if use_subproc:
        env = SubprocVecEnv(make_envs_for_vecenv(reward_fn, args.n_envs, fighter_index=0, ws_port=ws_port, use_subproc=True))
        print(f"[Phase 1] VecEnv: SubprocVecEnv ({args.n_envs} parallel processes)")
    else:
        env = DummyVecEnv(make_envs_for_vecenv(reward_fn, args.n_envs, fighter_index=0, ws_port=ws_port, use_subproc=False))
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
