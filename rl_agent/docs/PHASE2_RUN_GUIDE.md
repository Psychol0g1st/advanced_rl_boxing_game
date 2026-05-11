# Phase 2 — Self-Play Training: Run Guide

## Overview

Phase 2 trains a **robust generalist fighter** via self-play. The agent competes against a diverse pool of opponents — including past versions of itself — to develop strategies that work against any adversary, not just a single scripted opponent.

**Key difference from Phase 1:** No shaped rewards (damage, facing, distance). Only sparse terminal rewards (win/loss) + tiny step penalty. The agent must discover *how to fight* from first principles.

---

## Performance Optimizations

The training pipeline is optimized to saturate your CPU. On a 20-core machine:

| Component | Before | After | Speedup |
|---|---|---|---|
| VecEnv | DummyVecEnv (sequential) | SubprocVecEnv (parallel) | ~2.8× throughput |
| TS subprocesses | 1 per env (shared_process=False) | shared across envs in each process | fewer processes |
| PyTorch threads | 10 (default) | 4 (optimal for MLP) | ~1.4× update speed |
| n_envs | 8 (hardcoded) | Auto-detected from CPU count | saturates all cores |
| batch_size | 128 (hardcoded) | Auto-scaled: n_envs × 32 | better GPU-like throughput |
| DynamicOpponent | Broken (tuple unpack) | Fixed + handles model.predict() | works correctly |

**Result:** ~3,000-5,000 env-steps/s on 20 cores (vs ~1,800 before), cutting 5M-step training from ~4.5 hours to ~0.5-1 hour.

### Why 4 torch threads? 

Benchmarks showed PPO's MLP updates (2×[256,256]) run **fastest** with 4 threads. Beyond that, thread contention *slows down* updates:
- 4 threads: 2.9s for 8K steps
- 10 threads: 3.7s
- 20 threads: 14.2s

The other cores are free for the TypeScript env subprocesses.

### SubprocVecEnv vs DummyVecEnv

| Config | Throughput |
|---|---|
| DummyVecEnv, 8 envs, shared_process=False | 1,859 steps/s |
| DummyVecEnv, 8 envs, shared_process=True | 3,259 steps/s |
| SubprocVecEnv, 8 envs, shared_process=False | 5,257 steps/s |
| SubprocVecEnv, 16 envs, shared_process=False | 7,575 steps/s |

SubprocVecEnv runs each env in a separate process, giving true parallelism. The JSONL protocol issue from before is handled by the `DynamicOpponent` wrapper — each subprocess manages its own TS connection.

---

## Prerequisites

### 1. Phase 1 must be completed

Phase 2 initializes from the Phase 1 checkpoint (`checkpoints/dummy_v1.zip`). Verify it exists:

```bash
cd rl_agent
ls -la checkpoints/dummy_v1.zip
```

If missing, run Phase 1 first:

```bash
uv run train-phase1 --timesteps 500000
```

### 2. TypeScript simulation server must be available

Each parallel env manages its own TS subprocess. Verify the simulator works:

```bash
cd simulation
pnpm install
echo '{"cmd":"reset","seed":42}' | pnpm rl:headless -- --stdio
```

You should see a JSON response with `ok: true` and observation vectors.

---

## Quick Smoke Test (1-2 minutes)

```bash
cd rl_agent

# 4 envs, 10K steps — verify everything wires up correctly
uv run train-phase2 --timesteps 10000 --n-envs 4
```

**What to expect:**
- 4 SubprocVecEnv workers spawn
- Training starts with FPS ~2,000-5,000
- Checkpoints saved to `checkpoints/selfplay_*.zip`
- TensorBoard logs written to `logs/selfplay/`
- Final evaluation tournament runs against pool entries
- Takes ~1-2 minutes

---

## Full Training Run

### Auto-optimized (recommended)

```bash
cd rl_agent
uv run train-phase2
```

Auto-detects CPU count and configures:
- `n_envs`: auto (CPU count - 2, capped at 24)
- `batch_size`: auto (scaled to n_envs × 32)
- `torch threads`: 4 (optimal for PPO MLP)
- `VecEnv`: SubprocVecEnv (parallel)

### Manual tuning

```bash
# Maximum parallelism on a 20-core machine
uv run train-phase2 --n-envs 16 --batch-size 512 --timesteps 5000000

# Quick test with fewer envs
uv run train-phase2 --timesteps 500000 --n-envs 4

# Initialize from a specific checkpoint
uv run train-phase2 --init-checkpoint checkpoints/dummy_500000_steps.zip

# Larger batch for smoother gradients (slower per-step but more stable)
uv run train-phase2 --batch-size 256 --learning-rate 1e-4

# More frequent snapshots for detailed ELO tracking
uv run train-phase2 --snapshot-interval 50000 --eval-interval 200000
```

---

## What Happens During Training

### Opponent Pool Dynamics

The pool starts with:
1. **Current policy** (50%) — the agent plays against itself → Nash equilibrium
2. **Phase 1 dummy_v1** (10%) — keeps basic punching skills sharp
3. **Random uniform** (5%) — exploration safety net

Every 100K steps:
- The current policy is checkpointed and added to the pool as a **past snapshot**
- Pool grows: `snapshot_100k`, `snapshot_200k`, `snapshot_300k`, ...
- Old snapshots (beyond 5) are pruned
- Past snapshots shift from `past_100k` (20%) to `past_200k` (15%) as newer snapshots appear

### ELO Tracking

Every `--snapshot-interval` steps, current ELO of all pool members is recorded to `metrics/elo_history.json`.

### Evaluation Tournament

At the end of training, a round-robin runs:
- 20 episodes against each pool opponent + random + idle
- Win rates, KO rates, ring-out rates per matchup
- ELO ratings updated from results

---

## Output Files

| File | Description |
|---|---|
| `checkpoints/selfplay_50k.zip` | Checkpoint at 50K steps |
| `checkpoints/selfplay_100k.zip` | Checkpoint at 100K steps |
| `checkpoints/selfplay_v1.zip` | **Final model** |
| `logs/selfplay/PPO_*/` | TensorBoard logs |
| `metrics/elo_history.json` | ELO ratings over time |
| `metrics/selfplay_tournament.json` | Final tournament results |

### Viewing TensorBoard

```bash
cd rl_agent
uv run tensorboard --logdir logs/selfplay --port 6006
# Open http://localhost:6006
```

Watch: `ep_rew_mean` (↑), `ep_len_mean` (real fights: 500-1500), `entropy_loss` (↓).

---

## Success Criteria (from TRAINING_PLAN.md §4.9)

| Criterion | Target | How to Check |
|---|---|---|
| Current ELO > all past checkpoints | Strictly increasing ELO | `metrics/elo_history.json` |
| Win rate > 60% vs best past | >60% against strongest snapshot | Tournament results |
| Avg episode length > 500 ticks | Real fights, not instant KOs | TensorBoard `ep_len_mean` |
| Diverse win reasons | Mix of KO and ring-out | Tournament `ko_rate` + `ringout_rate` |

### Expected Timeline (20-core machine)

| Steps | Time | What to See |
|---|---|---|
| 0-100K | ~15 min | Agent beats random/idle easily. Win rate vs Phase 1 ~50%. |
| 100K-500K | ~45 min | Learns to beat dummy_v1 consistently. Self-play matches are chaotic. |
| 500K-1M | ~45 min | Strategy emerges: approaching, facing, punching. Ring-out wins appear. |
| 1M-3M | ~90 min | Refined fighting: combos, dodging, ring control. |
| 3M-5M | ~90 min | Diminishing returns. ELO plateaus. Policy converges. |

---

## Using the Trained Model

```bash
# Start inference server with self-play model
cd rl_agent
uv run python -m inference_server --checkpoint checkpoints/selfplay_v1.zip

# Or select in the game UI: ⚙ → 🧠 → pick "selfplay_v1" from dropdown
```

---

## Troubleshooting

### SubprocVecEnv deadlocks or hangs

The JSONL protocol can occasionally deadlock if a subprocess crashes. Try:
```bash
# Fall back to DummyVecEnv (slower but reliable)
uv run train-phase2 --n-envs 2
```
With `--n-envs` ≤ 3, the script automatically uses DummyVecEnv.

### "Phase 1 checkpoint not found"

```bash
uv run train-phase1 --timesteps 500000
# Then:
uv run train-phase2
```

### CPU usage is low

Check that `multiprocessing.set_start_method('spawn')` is being called (SubprocVecEnv requires it). Verify:
```bash
# Should show multiple python + node processes
ps aux | grep -E "python|tsx" | wc -l
```

You should see `2 + n_envs × 2` processes (1 main python, 1 TS subprocess for shared, plus n_envs workers each with a TS subprocess).

### Win rate against random stays low

With purely sparse rewards, early learning is slower than Phase 1. If after 500K steps win rate is still <30%:
- Increase `--ent-coef` to 0.01
- Reduce `--n-envs` to 4-8 for more stable gradients
- Consider adding a small damage bonus (breaks pure sparse design but helps bootstrapping)

---

## Architecture Reference

```
┌──────────────────────────────────────────────────┐
│              Phase 2 Training Loop                │
│                                                  │
│  ┌─────────┐     ┌──────────────┐               │
│  │ PPO     │     │ SubprocVecEnv │               │
│  │ (4 thr) │     │  (n_envs=16)  │               │
│  │         │     │  ┌───┐ ┌───┐  │               │
│  │ predict │←───→│  │E0│ │E1│… │               │
│  │ update  │     │  └─┬─┘ └─┬─┘  │               │
│  └─────────┘     │    │     │    │               │
│                  │  ┌─┴──┐┌─┴──┐ │               │
│                  │  │TS0 ││TS1 │ │               │
│                  │  │proc││proc│ │               │
│                  │  └────┘└────┘ │               │
│                  └──────────────┘               │
│                                                  │
│  Opponent pool (per env reset):                 │
│    DynamicOpponent.sample() at each reset       │
│    50% current, 20% past_100k, etc.             │
│                                                  │
│  Reward: sparse terminal only                   │
│    Win KO/RO: +10  Loss KO/RO: -10              │
│    Win timeout: +5   Loss timeout: -5           │
│    Step: -0.0005                                  │
└──────────────────────────────────────────────────┘
```

---

## Next Step: Phase 3

After Phase 2 completes successfully, the `selfplay_v1.zip` checkpoint serves as the starting point for **Phase 3 — Style Fine-Tuning** (aggressive, defensive, counter-puncher, balanced).