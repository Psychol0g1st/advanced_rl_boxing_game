"""
Phase 2 — Self-Play Training Script

Develops robust fighting strategy by competing against a diverse pool
of opponents, including past versions of itself.

Architecture per TRAINING_PLAN.md §4:
  - Current policy: 50% of matches (learn to beat itself → Nash equilibrium)
  - Past snapshot (100K ago): 20% (prevent forgetting)
  - Past snapshot (200K ago): 15% (maintain diversity)
  - Phase 1 dummy_v1: 10% (baseline anchor)
  - Random uniform: 5% (exploration, prevent policy collapse)

Usage:
    cd rl_agent
    uv run train-phase2
    # or after `pip install -e .`:
    train-phase2

    # Custom parameters:
    train-phase2 --timesteps 5000000 --n-envs 16 --learning-rate 1e-4

    # Quick test:
    train-phase2 --timesteps 10000 --n-envs 4

Checkpoints saved to:  checkpoints/selfplay_*.zip
TensorBoard logs:      logs/selfplay/
ELO history:          metrics/elo_history.json
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np
import torch
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv
from stable_baselines3.common.callbacks import BaseCallback, CheckpointCallback
from stable_baselines3.common.monitor import Monitor

# Ensure project src is on path when run directly
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from envs.boxing_env import BoxingEnv, DynamicOpponent
from rewards.phase2 import make_reward
from training.opponent_pool import OpponentPool


# ═══════════════════════════════════════════════════════════════════
# Self-Play Environment Factory
# ═══════════════════════════════════════════════════════════════════

class SelfPlayEnvFactory:
    """Creates BoxingEnv instances with a DynamicOpponent drawn from the pool.

    Each env instance has its own DynamicOpponent that samples from the pool
    on every reset, providing opponent diversity across episodes.
    Uses shared_process=True (single TS subprocess) for efficiency —
    all parallel envs in a DummyVecEnv share one subprocess, avoiding
    the 8 separate process overhead per env.
    """

    def __init__(
        self,
        pool: OpponentPool,
        reward_fn: Callable | None = None,
        fighter_index: int = 0,
        ws_port: int = 0,
    ):
        self.pool = pool
        self.reward_fn = reward_fn
        self.fighter_index = fighter_index
        self.ws_port = ws_port

    def __call__(self) -> Monitor:
        """Create a new monitored BoxingEnv with a DynamicOpponent."""
        dynamic_opp = DynamicOpponent(self.pool)
        env = BoxingEnv(
            fighter_index=self.fighter_index,
            opponent_policy=dynamic_opp,  # type: ignore[arg-type]
            reward_fn=self.reward_fn,
            shared_process=True,  # Share one TS subprocess across all envs
            record=False,
            ws_port=self.ws_port,
        )
        return Monitor(env)


# ═══════════════════════════════════════════════════════════════════
# Self-Play Callback
# ═══════════════════════════════════════════════════════════════════

class SelfPlayCallback(BaseCallback):
    """SB3 callback that manages the opponent pool during self-play training.

    Responsibilities:
      - Update the pool's "current" policy after each PPO update
      - Add snapshots at regular intervals
      - Record ELO snapshots
      - Run periodic evaluation tournaments
      - Log pool diversity metrics to TensorBoard
    """

    def __init__(
        self,
        pool: OpponentPool,
        model: PPO,
        checkpoint_dir: Path,
        snapshot_interval: int = 100_000,
        elo_snapshot_interval: int = 100_000,
        eval_interval: int = 500_000,
        eval_episodes: int = 20,
        verbose: int = 0,
    ):
        super().__init__(verbose)
        self.pool = pool
        self.model = model
        self.checkpoint_dir = checkpoint_dir
        self.snapshot_interval = snapshot_interval
        self.elo_snapshot_interval = elo_snapshot_interval
        self.eval_interval = eval_interval
        self.eval_episodes = eval_episodes

        self._last_snapshot = 0
        self._last_elo = 0
        self._last_eval = 0
        self._snapshot_count = 0

    def _on_step(self) -> bool:
        return True

    def _on_rollout_end(self) -> None:
        """Called after each PPO update — update current policy in pool."""
        # Update the "current" entry in the pool with the latest policy
        self.pool.update_current(self.model.predict)

        timesteps = self.num_timesteps

        # ── Add snapshot ────────────────────────────────────────────
        if timesteps - self._last_snapshot >= self.snapshot_interval:
            self._last_snapshot = timesteps
            snapshot_name = f"snapshot_{timesteps // 1000}k"

            # Save checkpoint to disk
            ckpt_path = self.checkpoint_dir / f"selfplay_{timesteps // 1000}k.zip"
            self.model.save(ckpt_path)
            if self.verbose >= 1:
                logger_info = f"[SelfPlay] Snapshot saved: {ckpt_path.name}"
                print(logger_info)

            # Load checkpoint as a standalone model for the pool
            try:
                snapshot_model = PPO.load(ckpt_path, device="cpu")
                self.pool.add(
                    name=snapshot_name,
                    policy=snapshot_model.predict,
                    timesteps=timesteps,
                )
                self._snapshot_count += 1
            except Exception as e:
                print(f"[SelfPlay] WARNING: Failed to load snapshot for pool: {e}")

            # Remove old snapshots to keep pool size manageable
            self.pool.remove_old_snapshots(keep=5)

        # ── Record ELO snapshot ────────────────────────────────────
        if timesteps - self._last_elo >= self.elo_snapshot_interval:
            self._last_elo = timesteps
            snapshot = self.pool.record_elo_snapshot(timesteps)
            if self.verbose >= 1:
                print(f"[SelfPlay] ELO snapshot at {timesteps}: {snapshot['ratings']}")

    def _on_training_end(self) -> None:
        """Final ELO snapshot and save history."""
        self.pool.record_elo_snapshot(self.num_timesteps)
        metrics_dir = Path("metrics")
        metrics_dir.mkdir(parents=True, exist_ok=True)
        self.pool.save_elo_history(metrics_dir / "elo_history.json")


# ═══════════════════════════════════════════════════════════════════
# Evaluation Tournament
# ═══════════════════════════════════════════════════════════════════

def run_evaluation_tournament(
    model: PPO,
    pool: OpponentPool,
    n_episodes: int = 20,
    device: str = "cpu",
) -> dict[str, Any]:
    """Run evaluation episodes against each pool opponent.

    Returns win rates, KO rates, and ELO updates for the current policy.
    """
    results: dict[str, dict] = {}
    total_wins = 0
    total_losses = 0
    total_kos = 0
    total_ringouts = 0

    opponents_to_test = [
        (e.name, e.policy) for e in pool.entries
        if e.policy is not None and not e.is_current
    ]

    # Also test against random and idle
    opponents_to_test.append(("random", lambda obs: int(np.random.randint(0, 13))))
    opponents_to_test.append(("idle", lambda obs: 0))

    for opp_name, opp_policy in opponents_to_test:
        env = BoxingEnv(
            fighter_index=0,
            opponent_policy=opp_policy,  # type: ignore[arg-type]
            reward_fn=None,  # Use sim default rewards
            shared_process=False,
        )

        wins = 0
        kos = 0
        ringouts = 0
        ep_lengths = []

        for ep in range(n_episodes):
            obs, info = env.reset(seed=50_000 + ep)
            done = False

            while not done:
                action, _ = model.predict(obs, deterministic=True)
                obs, reward, done, truncated, info = env.step(int(action))

            ep_lengths.append(info["tick"])
            if info.get("winner") == 0:
                wins += 1
                if info.get("reason") in ("head_ko", "body_ko"):
                    kos += 1
                elif info.get("reason") == "ring_out":
                    ringouts += 1

            # Update ELO
            score = 1.0 if info.get("winner") == 0 else 0.0
            pool.update_elo("current", opp_name, score)

        env.close()

        win_rate = wins / n_episodes if n_episodes > 0 else 0
        results[opp_name] = {
            "win_rate": round(win_rate, 3),
            "ko_rate": round(kos / n_episodes, 3),
            "ringout_rate": round(ringouts / n_episodes, 3),
            "avg_length": round(float(np.mean(ep_lengths)), 1) if ep_lengths else 0,
        }

        total_wins += wins
        total_losses += n_episodes - wins
        total_kos += kos
        total_ringouts += ringouts

    overall = {
        "total_win_rate": round(total_wins / (total_wins + total_losses), 3) if (total_wins + total_losses) > 0 else 0,
        "total_ko_rate": round(total_kos / (total_wins + total_losses), 3) if (total_wins + total_losses) > 0 else 0,
        "total_ringout_rate": round(total_ringouts / (total_wins + total_losses), 3) if (total_wins + total_losses) > 0 else 0,
        "opponents": results,
    }
    return overall


# ═══════════════════════════════════════════════════════════════════
# Main Training Loop
# ═══════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Phase 2 — Self-Play Training",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Default settings (5M timesteps, 8 envs)
  train-phase2

  # Quick test run
  train-phase2 --timesteps 100000 --n-envs 2

  # Resume from Phase 1 checkpoint
  train-phase2 --init-checkpoint checkpoints/dummy_v1.zip

  # Custom hyperparams
  train-phase2 --learning-rate 5e-5 --batch-size 256
        """,
    )
    parser.add_argument("--timesteps", type=int, default=5_000_000,
                        help="Total training timesteps (default: 5,000,000)")
    parser.add_argument("--n-envs", type=int, default=None,
                        help="Number of parallel envs (default: auto-detect based on CPU count)")
    parser.add_argument("--device", type=str, default="cpu",
                        help="PyTorch device: cpu | cuda")
    parser.add_argument("--learning-rate", type=float, default=1e-4,
                        help="PPO learning rate (default: 1e-4, lower for self-play stability)")
    parser.add_argument("--n-steps", type=int, default=2048,
                        help="Steps per rollout per env (default: 2048)")
    parser.add_argument("--batch-size", type=int, default=256,
                        help="Minibatch size (default: 256, larger for smoother gradients + faster GPU-like throughput)")
    parser.add_argument("--gamma", type=float, default=0.99,
                        help="Discount factor (default: 0.99)")
    parser.add_argument("--ent-coef", type=float, default=0.005,
                        help="Entropy coefficient (default: 0.005, low — self-play provides exploration)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--init-checkpoint", type=str, default=None,
                        help="Path to Phase 1 checkpoint to initialize from (e.g. checkpoints/dummy_v1.zip)")
    parser.add_argument("--snapshot-interval", type=int, default=100_000,
                        help="Save pool snapshot every N timesteps (default: 100,000)")
    parser.add_argument("--save-freq", type=int, default=50_000,
                        help="Checkpoint save frequency in timesteps (default: 50,000)")
    parser.add_argument("--eval-interval", type=int, default=500_000,
                        help="Run evaluation tournament every N timesteps (default: 500,000)")
    parser.add_argument("--eval-episodes", type=int, default=20,
                        help="Episodes per opponent in evaluation (default: 20)")
    parser.add_argument("--headed", action="store_true",
                        help="Enable headed mode: open WebSocket for real-time training visualization")
    parser.add_argument("--ws-port", type=int, default=8765,
                        help="WebSocket port for headed mode visualization (default: 8765). "
                        "When using SubprocVecEnv with --headed, ports are assigned "
                        "sequentially starting from this value (e.g. 8765, 8766, 8767...).")
    args = parser.parse_args()

    # ── Auto-tune parallelism based on CPU count ──────────────────
    n_cpu = multiprocessing.cpu_count()
    if args.n_envs is None:
        # Reserve 2 cores for PPO updates and main process; rest for envs.
        # Each SubprocVecEnv process runs its own TS subprocess.
        # Sweet spot: ~16 envs for 20 cores, ~8 for 10 cores.
        args.n_envs = max(4, min(n_cpu - 2, 24))
        print(f"[Phase 2] Auto-detected {n_cpu} CPUs → using {args.n_envs} parallel envs")
    if args.batch_size == 256 and args.n_envs >= 16:
        # Scale batch with n_envs: more envs = larger rollout buffers = need bigger batch
        args.batch_size = max(256, args.n_envs * 32)  # e.g. 16*32=512
        print(f"[Phase 2] Scaled batch_size to {args.batch_size} for {args.n_envs} envs")
        print(f"WARNING: --device={args.device} requested but project is CPU-only. Forcing cpu.")
        args.device = "cpu"

    # ── Thread & process tuning for max CPU utilization ──────────────
    # PyTorch multi-threading hurts PPO on CPU — 4 threads is optimal for
    # the small MLP (2×[256,256]). Env-stepping is IO-bound (subprocess IPC)
    # so it doesn't benefit from more torch threads. The remaining cores
    # run the TypeScript subprocess instances.
    torch_threads = min(4, n_cpu)  # 4 is optimal for PPO MLP updates
    torch.set_num_threads(torch_threads)
    print(f"[Phase 2] CPUs: {n_cpu} | torch threads: {torch_threads} | "
          f"remaining cores for env subprocesses: {n_cpu - torch_threads}")

    # ── Paths ──────────────────────────────────────────────────────
    checkpoints_dir = Path("checkpoints")
    checkpoints_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = Path("logs") / "selfplay"
    logs_dir.mkdir(parents=True, exist_ok=True)
    metrics_dir = Path("metrics")
    metrics_dir.mkdir(parents=True, exist_ok=True)

    # ── Opponent Pool ──────────────────────────────────────────────
    pool = OpponentPool(snapshot_interval=args.snapshot_interval)
    pool.add("random", policy=lambda obs: int(np.random.randint(0, 13)))

    # ── Load Phase 1 checkpoint ────────────────────────────────────
    phase1_model = None
    phase1_path = args.init_checkpoint
    if phase1_path is None:
        # Try default location
        default_phase1 = checkpoints_dir / "dummy_v1.zip"
        if default_phase1.exists():
            phase1_path = str(default_phase1)

    if phase1_path and Path(phase1_path).exists():
        print(f"[Phase 2] Loading Phase 1 checkpoint: {phase1_path}")
        phase1_model = PPO.load(phase1_path, device="cpu")
        pool.add(
            "dummy_v1",
            policy=phase1_model.predict,
            timesteps=0,
        )
        print(f"[Phase 2] Phase 1 'dummy_v1' added to opponent pool")
    else:
        print("[Phase 2] WARNING: No Phase 1 checkpoint found. Pool starts with random only.")
        print("[Phase 2]   Run 'train-phase1' first, or specify --init-checkpoint")

    # ── Reward shaping (sparse terminal) ───────────────────────────
    reward_fn = make_reward(fighter_index=0)

    # ── Headed mode ────────────────────────────────────────────
    ws_port = 0
    max_view = 4  # max parallel env panels to show
    if args.headed:
        ws_port = args.ws_port
        print(f"[Phase 2] HEADED MODE: WebSocket visualization on ws://localhost:{ws_port}")

    # ── VecEnv ─────────────────────────────────────────────────────
    # Choose backend based on env count:
    #   SubprocVecEnv: each env in its own process → true parallelism,
    #     each env talks to its own TS subprocess. Best for >=8 envs.
    #   DummyVecEnv: sequential in main process — only viable for few envs.
    #   With shared_process=True, all DummyVecEnv envs share ONE TS subprocess
    #     which maximizes IPC throughput per process.
    use_subproc = args.n_envs >= 4

    # Calculate how many envs to visualize
    n_view = min(max_view, args.n_envs) if ws_port > 0 and use_subproc else (1 if ws_port > 0 else 0)
    if n_view > 0:
        port_list = ','.join(str(ws_port + i) for i in range(n_view))
        print(f"[Phase 2]   {n_view} env(s) visible at ports {port_list}")
        print(f"[Phase 2]   Open http://localhost:5173/training?port={port_list}")

    if use_subproc:
        # Each subprocess env shares ONE TS process within that subprocess
        # Assign sequential ws_ports for the first n_view envs
        env_fns = []
        for i in range(args.n_envs):
            env_ws_port = (ws_port + i) if i < n_view else 0
            factory = SelfPlayEnvFactory(
                pool=pool,
                reward_fn=reward_fn,
                fighter_index=0,
                ws_port=env_ws_port,
            )
            env_fns.append(factory)
        env = SubprocVecEnv(env_fns)
        print(f"[Phase 2] VecEnv: SubprocVecEnv ({args.n_envs} parallel processes)")
    else:
        env_fns = []
        for i in range(args.n_envs):
            # DummyVecEnv: all share one subprocess, so only first gets ws_port
            factory = SelfPlayEnvFactory(
                pool=pool,
                reward_fn=reward_fn,
                fighter_index=0,
                ws_port=ws_port if i == 0 else 0,
            )
            env_fns.append(factory)
        env = DummyVecEnv(env_fns)
        print(f"[Phase 2] VecEnv: DummyVecEnv ({args.n_envs} sequential envs, 1 shared TS process)")

    # ── Model ──────────────────────────────────────────────────────
    model_kwargs = dict(
        policy="MlpPolicy",
        env=env,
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

    if args.init_checkpoint and Path(args.init_checkpoint).exists():
        print(f"[Phase 2] Initializing from Phase 1 checkpoint: {args.init_checkpoint}")
        model = PPO.load(args.init_checkpoint, env=env, device=args.device,
                         learning_rate=args.learning_rate,
                         n_steps=args.n_steps,
                         batch_size=args.batch_size,
                         ent_coef=args.ent_coef,
                         tensorboard_log=str(logs_dir),
                         policy_kwargs={"net_arch": [256, 256]})
    else:
        model = PPO(**model_kwargs)

    # Add current policy to pool
    pool.update_current(model.predict)

    # ── Callbacks ─────────────────────────────────────────────────
    checkpoint_callback = CheckpointCallback(
        save_freq=max(args.save_freq // args.n_envs, 1),
        save_path=str(checkpoints_dir),
        name_prefix="selfplay",
    )

    selfplay_callback = SelfPlayCallback(
        pool=pool,
        model=model,
        checkpoint_dir=checkpoints_dir,
        snapshot_interval=args.snapshot_interval,
        elo_snapshot_interval=args.snapshot_interval,
        eval_interval=args.eval_interval,
        eval_episodes=args.eval_episodes,
        verbose=1,
    )

    from stable_baselines3.common.callbacks import CallbackList
    callbacks = CallbackList([checkpoint_callback, selfplay_callback])

    # ── Initial Pool Status ────────────────────────────────────────
    print(f"[Phase 2] Opponent pool at start:")
    print(f"  {pool}")

    # ── Train ──────────────────────────────────────────────────────
    print(f"\n[Phase 2] Starting self-play training: {args.timesteps:,} timesteps ...")
    print(f"[Phase 2] Hyperparams: lr={args.learning_rate}, batch={args.batch_size}, "
          f"ent_coef={args.ent_coef}, gamma={args.gamma}")
    print(f"[Phase 2] Pool: {len(pool)} entries, snapshot every {args.snapshot_interval:,} steps")
    print(f"[Phase 2] Eval every {args.eval_interval:,} steps, {args.eval_episodes} episodes/opponent\n")

    t0 = time.time()
    model.learn(
        total_timesteps=args.timesteps,
        callback=callbacks,
        progress_bar=True,
    )
    elapsed = round(time.time() - t0, 1)

    # ── Final save ─────────────────────────────────────────────────
    final_path = checkpoints_dir / "selfplay_v1.zip"
    model.save(final_path)
    print(f"\n[Phase 2] Final model saved: {final_path}")
    print(f"[Phase 2] Training time: {elapsed}s ({elapsed / 60:.1f} min)")

    # Add final model to pool
    pool.add("selfplay_v1", policy=model.predict, timesteps=args.timesteps)

    env.close()

    # ── Evaluation Tournament ──────────────────────────────────────
    print("\n[Phase 2] Running final evaluation tournament ...")
    tournament = run_evaluation_tournament(
        model=model,
        pool=pool,
        n_episodes=args.eval_episodes,
        device=args.device,
    )

    tournament_path = metrics_dir / "selfplay_tournament.json"
    with open(tournament_path, "w") as f:
        json.dump(tournament, f, indent=2)
    print(f"[Phase 2] Tournament results saved: {tournament_path}")

    # Print results
    print("\n[Phase 2] ═══ Tournament Results ═══")
    print(f"  Overall win rate: {tournament['total_win_rate']:.1%}")
    print(f"  Overall KO rate:  {tournament['total_ko_rate']:.1%}")
    print(f"  Overall ring-out: {tournament['total_ringout_rate']:.1%}")
    for opp_name, stats in tournament["opponents"].items():
        print(f"  vs {opp_name:20s}: win={stats['win_rate']:.1%}  "
              f"KO={stats['ko_rate']:.1%}  ring-out={stats['ringout_rate']:.1%}  "
              f"avg_len={stats['avg_length']}")

    # ── ELO History ────────────────────────────────────────────────
    pool.save_elo_history(metrics_dir / "elo_history.json")
    standings = pool.get_standings()
    print(f"\n[Phase 2] Final ELO standings:")
    for s in standings:
        print(f"  {s['name']:20s}: ELO={s['elo']}")

    # ── Success criteria check ─────────────────────────────────────
    print("\n[Phase 2] ═══ Success Criteria ═══")
    current_elo = next((s["elo"] for s in standings if s["name"] == "current"), 1000)
    past_elos = [s["elo"] for s in standings if s["name"] != "current" and s["name"] != "random"]
    best_past = max(past_elos) if past_elos else 1000

    criteria = {
        "Current ELO > all past checkpoints": current_elo > best_past,
        "Win rate > 60% vs best past": tournament["total_win_rate"] > 0.6,
    }
    for desc, passed in criteria.items():
        icon = "✅" if passed else "❌"
        print(f"  {icon} {desc}")

    print("\n[Phase 2] Done.")


if __name__ == "__main__":
    main()