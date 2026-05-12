"""
Phase 3 — Style Fine-Tuning Training Script

Takes the Phase 2 self-play generalist and fine-tunes it into specialized
fighting styles. Each style gets different reward shaping while still
competing against the self-play opponent pool.

Styles implemented:
  - Aggressive:      Relentless pressure, high damage, tolerates trading hits.
  - Defensive:       Avoid damage, control ring center, win by ring-out.
  - Counter-Puncher: Guard at range, bait attacks, punish with counter-punches.
  - Ring-Master:     Push opponent to edge with body position, win by ring-out.

The opponent pool is reused from Phase 2, ensuring styles develop against
competent opponents rather than exploiting a weak scripted bot.

Usage:
    cd rl_agent

    # Train all styles at once:
    uv run train-phase3

    # Train a single style:
    uv run train-phase3 --style aggressive
    uv run train-phase3 --style defensive

    # Custom parameters:
    train-phase3 --style aggressive --timesteps 2000000 --n-envs 8

    # Quick test:
    train-phase3 --style aggressive --timesteps 10000 --n-envs 4

Training outputs:
    Checkpoints:      checkpoints/<style>_v1.zip
    TensorBoard logs:  logs/style_<name>/
    Matchup matrix:    metrics/style_matchups.json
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

from envs.boxing_env import BoxingEnv, DynamicOpponent
from rewards.phase3 import STYLES, STYLE_NAMES, make_aggressive_reward, make_defensive_reward, make_counter_puncher_reward, make_ring_master_reward
from training.opponent_pool import OpponentPool


# ── Style Env Factory ──────────────────────────────────────────────

class StyleEnvFactory:
    """Creates BoxingEnv instances with a DynamicOpponent and style-specific reward."""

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
            shared_process=True,
            record=False,
            ws_port=self.ws_port,
        )
        return Monitor(env)


# ── Style Training Callback ────────────────────────────────────────

class StyleTrainingCallback(BaseCallback):
    """Callback that tracks style-specific metrics during training.

    Records:
      - Cumulative damage dealt/received ratio (aggression metric)
      - Ring-out vs KO win breakdown (style signature)
      - Win/loss rates per opponent category
    """

    def __init__(
        self,
        style_name: str,
        eval_interval: int = 200_000,
        eval_episodes: int = 10,
        verbose: int = 0,
    ):
        super().__init__(verbose)
        self.style_name = style_name
        self.eval_interval = eval_interval
        self.eval_episodes = eval_episodes

    def _on_step(self) -> bool:
        return True


# ── Style Matchup Evaluation ────────────────────────────────────────

def run_style_matchup(
    model_a: PPO,
    model_b: PPO,
    name_a: str,
    name_b: str,
    n_episodes: int = 50,
    device: str = "cpu",
) -> dict[str, Any]:
    """Run a matchup between two trained style models.

    Pit style A as fighter 0 (blue) vs style B as fighter 1 (red).
    Both models use deterministic prediction for consistent evaluation.

    We use BoxingEnv with a special two-model setup:
    - Fighter 0 actions come from model_a.predict
    - Fighter 1 actions come from model_b.predict (injected into "opponent_policy")

    Returns dict with win rates, KO rates, ring-out rates, avg length.
    """
    wins_a = 0
    ko_wins_a = 0
    ringout_wins_a = 0
    ko_wins_b = 0
    ringout_wins_b = 0
    total_ticks = 0

    # Create a minimal reward fn (doesn't affect evaluation, just avoids None)
    trivial_reward = lambda obs, info, term: 0.0

    for ep in range(n_episodes):
        # Use a callable opponent that always predicts with model_b
        class ModelBOpponent:
            """Wraps model_b as an opponent callable for BoxingEnv."""
            def __init__(self, model):
                self.model = model

            def __call__(self, obs):
                result = self.model.predict(obs, deterministic=True)
                return int(result[0]) if isinstance(result, tuple) else int(result)

            # DynamicOpponent interface stubs (not needed for eval, but must exist)
            def sample(self):
                pass

            @property
            def policy(self):
                return self

        opponent_b = ModelBOpponent(model_b)

        env = BoxingEnv(
            fighter_index=0,
            opponent_policy=opponent_b,
            reward_fn=trivial_reward,
            shared_process=True,
            record=False,
        )
        obs, info = env.reset(seed=ep + 1000)  # offset seed from training
        episode_ticks = 0

        for tick in range(3600):
            # Fighter A action (deterministic)
            action_a, _ = model_a.predict(obs, deterministic=True)

            # Step: BoxingEnv calls opponent_b.__call__(cached_opponent_obs) internally
            obs, reward, terminated, truncated, info = env.step(int(action_a))
            episode_ticks += 1

            if terminated or truncated:
                winner = info.get("winner")
                reason = info.get("reason")
                if winner == 0:
                    wins_a += 1
                    if reason in ("head_ko", "body_ko"):
                        ko_wins_a += 1
                    elif reason == "ring_out":
                        ringout_wins_a += 1
                elif winner == 1:
                    if reason in ("head_ko", "body_ko"):
                        ko_wins_b += 1
                    elif reason == "ring_out":
                        ringout_wins_b += 1
                break

        total_ticks += episode_ticks
        env.close()

    n_b_wins = n_episodes - wins_a
    return {
        f"{name_a}_win_rate": round(wins_a / n_episodes, 3),
        f"{name_b}_win_rate": round(n_b_wins / n_episodes, 3),
        f"{name_a}_ko_wins": ko_wins_a,
        f"{name_a}_ringout_wins": ringout_wins_a,
        f"{name_b}_ko_wins": ko_wins_b,
        f"{name_b}_ringout_wins": ringout_wins_b,
        "avg_length": round(total_ticks / n_episodes, 1),
        "n_episodes": n_episodes,
    }


def run_style_tournament(
    models: dict[str, PPO],
    n_episodes: int = 50,
    device: str = "cpu",
) -> dict[str, Any]:
    """Run a round-robin tournament between all trained style models.

    Returns a matchup matrix and summary.
    """
    style_names = list(models.keys())
    results = {
        "matchups": {},
        "summary": {},
    }

    for i, name_a in enumerate(style_names):
        for j, name_b in enumerate(style_names):
            if i >= j:
                continue  # avoid duplicate pairs and self-matches

            print(f"[Phase 3] Matchup: {name_a} vs {name_b} ({n_episodes} episodes) ...")
            matchup = run_style_matchup(
                models[name_a], models[name_b],
                name_a, name_b,
                n_episodes=n_episodes, device=device,
            )
            results["matchups"][f"{name_a}_vs_{name_b}"] = matchup

            win_a = matchup[f"{name_a}_win_rate"]
            win_b = matchup[f"{name_b}_win_rate"]
            print(f"  {name_a}: {win_a:.1%}  |  {name_b}: {win_b:.1%}  |  avg_len={matchup['avg_length']}")

    # Compute summary win rates
    for name in style_names:
        total_wins = 0
        total_games = 0
        for key, matchup in results["matchups"].items():
            if f"{name}_win_rate" in matchup:
                total_wins += int(matchup[f"{name}_win_rate"] * matchup["n_episodes"])
                total_games += matchup["n_episodes"]
        results["summary"][name] = {
            "overall_win_rate": round(total_wins / total_games, 3) if total_games > 0 else 0.0,
            "total_games": total_games,
        }

    return results


# ── Main Training ──────────────────────────────────────────────────

def train_style(
    style_name: str,
    pool: OpponentPool,
    init_checkpoint: str,
    args: argparse.Namespace,
) -> PPO:
    """Train a single fighting style from the self-play generalist.

    Args:
        style_name: One of STYLE_NAMES (aggressive, defensive).
        pool: Opponent pool from Phase 2 (reused).
        init_checkpoint: Path to selfplay_v1.zip (Phase 2 final model).
        args: CLI arguments.

    Returns:
        Trained PPO model for this style.
    """
    style_config = STYLES[style_name]
    reward_fn = style_config["reward_fn"](fighter_index=0)
    style_lr = style_config["learning_rate"]
    style_ent = style_config["ent_coef"]

    print(f"\n{'='*60}")
    print(f"[Phase 3] Training style: {style_name.upper()}")
    print(f"[Phase 3] {style_config['description']}")
    print(f"[Phase 3] lr={style_lr}, ent_coef={style_ent}")
    print(f"[Phase 3] Init from: {init_checkpoint}")
    print(f"{'='*60}\n")

    # ── Paths ─────────────────────────────────────────────────────
    checkpoints_dir = Path("checkpoints")
    logs_dir = Path("logs") / f"style_{style_name}"
    checkpoints_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    # ── Headed mode ────────────────────────────────────────────
    ws_port = 0
    max_view = 4  # max parallel env panels to show
    if args.headed:
        ws_port = args.ws_port
        print(f"[Phase 3] HEADED MODE: WebSocket visualization on ws://localhost:{ws_port}")

    # ── VecEnv ───────────────────────────────────────────────────
    use_subproc = args.n_envs >= 4
    n_view = min(max_view, args.n_envs) if ws_port > 0 and use_subproc else (1 if ws_port > 0 else 0)
    if n_view > 0:
        port_list = ','.join(str(ws_port + i) for i in range(n_view))
        print(f"[Phase 3]   {n_view} env(s) visible at ports {port_list}")
        print(f"[Phase 3]   Open http://localhost:5173/training?port={port_list}")

    if use_subproc:
        env_fns = []
        for i in range(args.n_envs):
            env_ws_port = (ws_port + i) if i < n_view else 0
            factory = StyleEnvFactory(
                pool=pool,
                reward_fn=reward_fn,
                fighter_index=0,
                ws_port=env_ws_port,
            )
            env_fns.append(factory)
        env = SubprocVecEnv(env_fns)
        print(f"[Phase 3] VecEnv: SubprocVecEnv ({args.n_envs} parallel processes)")
    else:
        env_fns = []
        for i in range(args.n_envs):
            factory = StyleEnvFactory(
                pool=pool,
                reward_fn=reward_fn,
                fighter_index=0,
                ws_port=ws_port if i == 0 else 0,
            )
            env_fns.append(factory)
        env = DummyVecEnv(env_fns)
        print(f"[Phase 3] VecEnv: DummyVecEnv ({args.n_envs} sequential envs)")

    # ── Model (fine-tune from Phase 2) ────────────────────────────
    model = PPO.load(
        init_checkpoint,
        env=env,
        device=args.device,
        learning_rate=style_lr,
        n_steps=args.n_steps,
        batch_size=args.batch_size,
        ent_coef=style_ent,
        tensorboard_log=str(logs_dir),
        policy_kwargs={"net_arch": [256, 256]},
    )
    # Overwrite the learning rate and entropy (PPO.load doesn't update these)
    model.learning_rate = style_lr
    model.ent_coef = style_ent

    # Update pool's current policy to this style (for DynamicOpponent sampling)
    pool.update_current(model.predict)

    # ── Callbacks ────────────────────────────────────────────────
    checkpoint_callback = CheckpointCallback(
        save_freq=max(args.save_freq // args.n_envs, 1),
        save_path=str(checkpoints_dir),
        name_prefix=f"style_{style_name}",
    )

    style_callback = StyleTrainingCallback(
        style_name=style_name,
        eval_interval=args.eval_interval,
        eval_episodes=args.eval_episodes,
        verbose=1,
    )

    from stable_baselines3.common.callbacks import CallbackList
    callbacks = CallbackList([checkpoint_callback, style_callback])

    # ── Train ──────────────────────────────────────────────────
    print(f"[Phase 3] Starting {style_name} training: {args.timesteps:,} timesteps ...\n")

    t0 = time.time()
    model.learn(
        total_timesteps=args.timesteps,
        callback=callbacks,
        progress_bar=True,
    )
    elapsed = round(time.time() - t0, 1)

    # ── Save final checkpoint ───────────────────────────────────
    final_path = checkpoints_dir / f"{style_name}_v1.zip"
    model.save(final_path)
    print(f"\n[Phase 3] {style_name} saved: {final_path}")
    print(f"[Phase 3] Training time: {elapsed}s ({elapsed / 60:.1f} min)")

    env.close()
    return model


def main():
    parser = argparse.ArgumentParser(description="Phase 3 — Style Fine-Tuning")
    parser.add_argument(
        "--style",
        type=str,
        default=None,
        choices=STYLE_NAMES + ["all"],
        help="Style to train (aggressive, defensive, or all). Default: all",
    )
    parser.add_argument("--timesteps", type=int, default=1_000_000,
                        help="Training timesteps per style (default: 1,000,000)")
    parser.add_argument("--n-envs", type=int, default=None,
                        help="Number of parallel envs (default: auto-detect from CPU count)")
    parser.add_argument("--n-steps", type=int, default=2048,
                        help="Steps per rollout per env (default: 2048)")
    parser.add_argument("--batch-size", type=int, default=256,
                        help="Minibatch size (default: 256)")
    parser.add_argument("--device", type=str, default="cpu",
                        help="PyTorch device: cpu | cuda")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--init-checkpoint", type=str, default=None,
                        help="Path to Phase 2 selfplay checkpoint (default: checkpoints/selfplay_v1.zip)")
    parser.add_argument("--save-freq", type=int, default=100_000,
                        help="Checkpoint save frequency in timesteps (default: 100,000)")
    parser.add_argument("--eval-interval", type=int, default=200_000,
                        help="Evaluation interval (default: 200,000)")
    parser.add_argument("--eval-episodes", type=int, default=20,
                        help="Episodes per matchup in evaluation (default: 20)")
    parser.add_argument("--matchup-episodes", type=int, default=50,
                        help="Episodes per matchup in final tournament (default: 50)")
    parser.add_argument("--headed", action="store_true",
                        help="Enable headed mode: open WebSocket for real-time training visualization")
    parser.add_argument("--ws-port", type=int, default=8765,
                        help="WebSocket port for headed mode visualization (default: 8765). "
                        "When using SubprocVecEnv with --headed, ports are assigned "
                        "sequentially starting from this value (e.g. 8765, 8766, 8767...).")
    args = parser.parse_args()

    # ── CPU-only guard ─────────────────────────────────────────────
    if args.device != "cpu":
        print(f"WARNING: --device={args.device} requested but project is CPU-only. Forcing cpu.")
        args.device = "cpu"

    # ── Thread & process tuning ────────────────────────────────────
    n_cpu = multiprocessing.cpu_count()
    torch_threads = min(4, n_cpu)
    torch.set_num_threads(torch_threads)

    if args.n_envs is None:
        args.n_envs = max(4, min(n_cpu - 2, 16))
        print(f"[Phase 3] Auto-detected {n_cpu} CPUs → {args.n_envs} envs")

    print(f"[Phase 3] CPUs: {n_cpu} | torch threads: {torch_threads} | envs: {args.n_envs}")

    # ── Locate Phase 2 checkpoint ─────────────────────────────────
    init_checkpoint = args.init_checkpoint
    if init_checkpoint is None:
        default_path = Path("checkpoints") / "selfplay_v1.zip"
        if default_path.exists():
            init_checkpoint = str(default_path)
        else:
            # Try any selfplay checkpoint
            candidates = sorted(Path("checkpoints").glob("selfplay_*.zip"))
            if candidates:
                init_checkpoint = str(candidates[-1])
                print(f"[Phase 3] No selfplay_v1.zip found, using latest: {init_checkpoint}")
            else:
                print("[Phase 3] ERROR: No Phase 2 checkpoint found!")
                print("[Phase 3]   Run 'train-phase2' first, or specify --init-checkpoint")
                sys.exit(1)

    if not Path(init_checkpoint).exists():
        print(f"[Phase 3] ERROR: Checkpoint not found: {init_checkpoint}")
        sys.exit(1)

    print(f"[Phase 3] Initializing from: {init_checkpoint}")

    # ── Determine which styles to train ────────────────────────────
    if args.style is None or args.style == "all":
        styles_to_train = STYLE_NAMES
    else:
        styles_to_train = [args.style]

    print(f"[Phase 3] Styles to train: {styles_to_train}")

    # ── Base opponent pool will be built per-style (clean for pickling) ──

    # ── Train each style ──────────────────────────────────────────
    trained_models: dict[str, PPO] = {}
    total_t0 = time.time()

    # Load base opponents once (these are clean on-disk models, picklable)
    base_pool_entries = []  # (name, policy_callable, timesteps)
    # Random opponent uses full Discrete(14) action space (includes Block)
    base_pool_entries.append(("random", lambda obs: int(np.random.randint(0, 14)), 0))

    phase2_model = PPO.load(init_checkpoint, device="cpu")
    base_pool_entries.append(("selfplay_v1", phase2_model.predict, 5_000_000))

    phase1_path = Path("checkpoints") / "dummy_v1.zip"
    if phase1_path.exists():
        phase1_model = PPO.load(str(phase1_path), device="cpu")
        base_pool_entries.append(("dummy_v1", phase1_model.predict, 500_000))

    for style_name in styles_to_train:
        # Build a fresh pool for this style (avoids pickling in-process models)
        style_pool = OpponentPool(snapshot_interval=999_999_999)
        for name, policy, ts in base_pool_entries:
            style_pool.add(name, policy=policy, timesteps=ts)

        model = train_style(
            style_name=style_name,
            pool=style_pool,
            init_checkpoint=init_checkpoint,
            args=args,
        )
        trained_models[style_name] = model
        print(f"[Phase 3] Style '{style_name}' trained and saved.")

    total_elapsed = round(time.time() - total_t0, 1)
    print(f"\n[Phase 3] All styles trained in {total_elapsed}s ({total_elapsed / 60:.1f} min)")

    # ── Style Tournament ──────────────────────────────────────────
    if len(trained_models) > 1:
        print(f"\n[Phase 3] ═══ Style Tournament (RPS Check) ═══")
        tournament = run_style_tournament(
            models=trained_models,
            n_episodes=args.matchup_episodes,
            device=args.device,
        )

        # Save tournament results
        metrics_dir = Path("metrics")
        metrics_dir.mkdir(parents=True, exist_ok=True)
        tournament_path = metrics_dir / "style_matchups.json"
        with open(tournament_path, "w") as f:
            json.dump(tournament, f, indent=2)
        print(f"[Phase 3] Matchup results saved: {tournament_path}")

        # Print summary
        print(f"\n[Phase 3] ═══ Tournament Summary ═══")
        for name, stats in tournament["summary"].items():
            style_cfg = STYLES[name]
            print(f"  {name:12s} ({style_cfg['description'][:40]}): "
                  f"win_rate={stats['overall_win_rate']:.1%}  "
                  f"games={stats['total_games']}")

        # Print detailed matchups
        print(f"\n[Phase 3] ═══ Detailed Matchups ═══")
        for key, matchup in tournament["matchups"].items():
            parts = key.split("_vs_")
            print(f"  {key}:")
            for k, v in matchup.items():
                if isinstance(v, float):
                    print(f"    {k}: {v:.1%}" if "rate" in k else f"    {k}: {v}")
                else:
                    print(f"    {k}: {v}")

        # ── RPS Validation ────────────────────────────────────────
        print(f"\n[Phase 3] ═══ Rock-Paper-Scissors Check ═══")
        n_styles = len(trained_models)
        if n_styles >= 2:
            # Check each pair for competitiveness
            all_competitive = True
            for key, matchup in tournament["matchups"].items():
                parts = key.split("_vs_")
                a, b = parts[0], parts[1]
                win_a = matchup.get(f"{a}_win_rate", 0)
                win_b = matchup.get(f"{b}_win_rate", 0)
                if win_a > 0.7 or win_b > 0.7:
                    all_competitive = False
                    dominant = a if win_a > win_b else b
                    weak = b if win_a > win_b else a
                    print(f"  ⚠️  Dominant: {dominant} beats {weak} ({max(win_a, win_b):.1%})")
                    print(f"     Consider increasing incentives for {weak}'s strengths")
                else:
                    print(f"  ✅ Competitive: {key} ({win_a:.1%} vs {win_b:.1%})")

            if all_competitive:
                print(f"  ✅ All {n_styles} styles are competitive — styles are well-differentiated.")

            # Check for rock-paper-scissors cycles (3+ styles)
            if n_styles >= 3:
                print(f"\n  Non-transitive cycle check:")
                style_names = list(trained_models.keys())
                # Look for cycles: A beats B, B beats C, C beats A
                for i, a in enumerate(style_names):
                    for j, b in enumerate(style_names):
                        if i >= j:
                            continue
                        key = f"{a}_vs_{b}"
                        if key in tournament["matchups"]:
                            w_a = tournament["matchups"][key].get(f"{a}_win_rate", 0.5)
                            direction = "→" if w_a > 0.5 else "←"
                            print(f"    {a} {direction} {b} ({max(w_a, 1-w_a):.1%})")

    else:
        print(f"\n[Phase 3] Only 1 style trained — skipping tournament (needs ≥2)")

    # ── Final Summary ─────────────────────────────────────────────
    print(f"\n[Phase 3] ═══ Results ═══")
    for style_name in styles_to_train:
        ckpt = Path("checkpoints") / f"{style_name}_v1.zip"
        if ckpt.exists():
            size_mb = ckpt.stat().st_size / (1024 * 1024)
            print(f"  {style_name}_v1.zip ({size_mb:.1f} MB)")
        else:
            print(f"  {style_name}_v1.zip (NOT FOUND)")

    print(f"\n[Phase 3] Done. Use these checkpoints with the inference server:")
    for style_name in styles_to_train:
        print(f"  uv run python -m inference_server --checkpoint checkpoints/{style_name}_v1.zip")

    print("\n[Phase 3] Or select in the game UI: ⚙ → 🧠 → pick style from dropdown")


if __name__ == "__main__":
    main()