# RL Boxing Arena — Training Plan v2

**Status:** 📋 Planning phase  
**Date:** 2026-05-11  
**Previous approach:** Removed (scripted-opponent curriculum + style-specific reward shaping)

---

## 1. Design Philosophy

The old approach used a **scripted opponent** (hand-coded `scriptedAction()` in `FightEnv.ts`) as the primary training adversary. This had several problems:

- The scripted opponent is trivially weak — a moderately trained agent KOs it in ~103 ticks.
- It cannot adapt or pressure the learner in varied ways.
- Style differentiation (aggressive/defensive/counter) collapsed because all styles converged on "rush-down KO."
- The 13-action discrete space + style-specific reward weights overfit to the scripted opponent's rigid patterns.

**New approach:** Three distinct training phases using only a **dummy** (static opponent) and **self-play** (agent vs itself or past versions). No hand-crafted opponent logic.

---

## 2. Current Infrastructure (Preserved)

These files are kept as the bridge between TypeScript simulation and Python RL:

```
simulation/
├── src/lib/arena/
│   ├── FightEnv.ts          ← Core simulation (reset, step, physics, rewards)
│   ├── Config.ts            ← All parameters
│   └── Physics.ts           ← 2D math helpers
├── src/lib/server/
│   ├── rl_env.ts            ← Session-based FightEnv manager
│   └── rl_simulator.ts      ← JSONL protocol headless simulator
├── src/routes/api/rl/
│   ├── reset/+server.ts     ← HTTP API: reset env
│   ├── step/+server.ts      ← HTTP API: step env
│   ├── state/+server.ts     ← HTTP API: get state
│   └── predict/+server.ts   ← Proxy to Python inference server

rl_agent/
├── src/envs/boxing_env.py   ← Gymnasium wrapper (spawns TS process)
├── src/inference_server.py  ← FastAPI server for model predictions
├── pyproject.toml           ← Dependencies (SB3, torch, gymnasium, etc.)
```

---

## 3. Phase 1 — Dummy Training (Basic Skills)

**Goal:** Teach the agent fundamental motor skills against a stationary target.

### 3.1 Environment Setup

- Opponent: **static dummy** (`opponent_policy="idle"` in `BoxingEnv`)
  - Dummy does NOT move, does NOT punch, does NOT rotate.
  - Position: fixed at ring center or random offset within 50 units.
- Agent starts at random position 100–200 units from dummy.
- Ring-out disabled (or ring radius doubled) so the agent can't win by pushing.
- Win condition: **only KO** (head KO or body KO).

### 3.2 Action Space

Keep the existing 13-action discrete space:

```
0: Idle
1: MoveForward    2: MoveBackward
3: MoveLeft       4: MoveRight
5: TurnLeft       6: TurnRight
7: PunchLeft      8: PunchRight
9: MoveForwardTurnLeft   10: MoveForwardTurnRight
11: MoveBackwardTurnLeft 12: MoveBackwardTurnRight
```

### 3.3 Observation Space

Keep the existing 35-dim ego-centric observation vector from `FightEnv.getObservation()`.

### 3.4 Reward Design

Simple reward shaping focused ONLY on punching:

| Signal | Weight | Purpose |
|---|---|---|
| `damage_dealt` | +0.05 | Reward landing any punch |
| `head_hit_bonus` | +0.03 | Extra for head hits |
| `step_penalty` | -0.001 | Anti-stall |
| `facing_opponent` | +0.001 | Face the dummy |
| `distance_to_opponent` | -0.0005 × dist | Encourage closing range |
| `win_by_ko` | +10.0 | Terminal: knockout |
| `timeout` | -5.0 | Terminal: failure to KO |

**No:** ring rewards, damage-received penalty, counter bonuses, or style-specific weights.

### 3.5 Training Configuration

```
Algorithm:     PPO (Stable-Baselines3)
Policy:        MlpPolicy (2×[256,256])
Timesteps:     500,000
Learning rate: 3e-4
n_steps:       2048
Batch size:    64
Gamma:         0.99
Entropy coef:  0.02  (high exploration for basic skill acquisition)
Parallel envs: 4
```

### 3.6 Success Criteria

- Agent reliably approaches dummy (avg distance < 80 units at end of episode)
- Consistently lands punches (avg damage_dealt > 50 per episode)
- KOs dummy in < 1200 ticks (20 seconds)
- Win rate > 80% (by KO)

### 3.7 Output

- Saved checkpoint: `checkpoints/dummy_v1.zip`
- TensorBoard logs: `logs/dummy/`

---

## 4. Phase 2 — Self-Play Training (Advanced Fighting)

**Goal:** Develop robust fighting strategy by competing against a diverse pool of opponents, including past versions of itself.

### 4.1 Self-Play Architecture

```
┌──────────────────────────────────────────┐
│              Training Loop                │
│                                          │
│  ┌─────────┐         ┌──────────┐       │
│  │ Agent A │ ◄─step─► │ FightEnv │       │
│  │ (learner)│         │          │       │
│  └─────────┘         │  Agent B │       │
│                      │(opponent)│       │
│                      └──────────┘       │
│                                          │
│  Opponent pool:                          │
│    - current policy (50% of matches)     │
│    - past checkpoint from 100K steps ago │
│    - past checkpoint from 200K steps ago │
│    - dummy_v1 from Phase 1 (10%)         │
│    - random policy (5%)                  │
└──────────────────────────────────────────┘
```

### 4.2 Opponent Pool Strategy

| Opponent | Probability | Purpose |
|---|---|---|
| Current policy | 50% | Learn to beat itself (Nash equilibrium) |
| Past snapshot (100K ago) | 20% | Prevent forgetting, stable progression |
| Past snapshot (200K ago) | 15% | Maintain diversity |
| Phase 1 dummy_v1 | 10% | Baseline anchor |
| Random uniform | 5% | Exploration, prevent policy collapse |

**Snapshot frequency:** Save a checkpoint every 50,000 timesteps. Add it to the pool.

### 4.3 Environment Setup

- Both fighters are active. Agent A is the "learner," Agent B is drawn from opponent pool.
- Agent A always starts as fighter 0 (blue), Agent B as fighter 1 (red).
- Ring radius: **350 units** (current config).
- Ring-out and KO win conditions both active.
- Max episode: 3600 ticks (60 seconds).

### 4.4 Action Space

Same 13-action discrete space for both agents.

### 4.5 Observation Space

Same 35-dim ego-centric vector.

### 4.6 Reward Design

**Simple, symmetric terminal rewards ONLY.** No shaped rewards during self-play.

| Signal | Weight |
|---|---|
| `win_by_ko`        | +10.0 |
| `win_by_ring_out`  | +10.0 |
| `win_by_timeout`   | +5.0  |
| `loss_by_ko`       | -10.0 |
| `loss_by_ring_out` | -10.0 |
| `loss_by_timeout`  | -5.0  |
| `step_penalty`     | -0.0005 |

**Rationale:** Shaped rewards (damage, facing, ring position) introduce human bias and can be exploited. Self-play with sparse terminal rewards forces the agent to discover strategy from first principles. The agents must learn: "winning is good, losing is bad, stalling is costly."

### 4.7 Training Configuration

```
Algorithm:       PPO
Policy:          MlpPolicy (2×[256,256])
Timesteps:       5,000,000
Learning rate:   1e-4   (lower for stability in self-play)
n_steps:         2048
Batch size:      128    (larger for smoother gradients)
Gamma:           0.99
Entropy coef:    0.005  (low — let self-play diversity handle exploration)
Parallel envs:   8
```

### 4.8 ELO Tracking

Maintain an ELO rating for every checkpoint in the pool. After each 100K timesteps:

1. Run a round-robin tournament (10 matches per pair)
2. Update ELO ratings
3. Log win rates, KO rates, ring-out rates per matchup

This provides a stable metric for "is the agent improving?" independent of any single opponent.

### 4.9 Success Criteria

- Current policy ELO > all past checkpoints
- Win rate > 60% against the best past checkpoint
- Avg episode length > 500 ticks (fights are real, not instant KOs)
- Diverse win reasons (mix of KO and ring-out)

### 4.10 Output

- Checkpoints: `checkpoints/selfplay_50k.zip`, `selfplay_100k.zip`, ... every 50K steps
- Final: `checkpoints/selfplay_v1.zip`
- ELO history: `metrics/elo_history.json`
- TensorBoard: `logs/selfplay/`

---

## 5. Phase 3 — Style Fine-Tuning

**Goal:** Take the self-play generalist and fine-tune specialized fighting styles: Defensive, Aggressive, Counter-Puncher, Balanced.

### 5.1 Approach

Start from the Phase 2 `selfplay_v1` checkpoint. Fine-tune with **style-specific reward shaping** while still using self-play opponents.

Unlike the old approach (which trained styles against a weak scripted opponent), here the opponent pool still contains competent fighters from Phase 2. This forces styles to be REAL strategies, not exploits of a dumb bot.

### 5.2 Style Definitions

#### Defensive
- **Behavior:** Avoid damage, control ring center, win by attrition or ring-out. Rarely initiates exchanges.
- **Reward adjustments:**
  - `damage_received`: -0.08 (heavy penalty for being hit)
  - `ring_center`: +0.003 (stay center)
  - `damage_dealt`: +0.01 (low — not the priority)
  - `win_by_ring_out`: +15.0 (preferred win method)
- **PPO overrides:** `ent_coef=0.008`, `lr=2e-4`

#### Aggressive
- **Behavior:** Relentless pressure, high damage output, tolerates trading hits. Wins by KO.
- **Reward adjustments:**
  - `damage_dealt`: +0.08 (heavy reward for offense)
  - `damage_received`: -0.005 (barely care about getting hit)
  - `facing_opponent`: +0.003 (stay engaged)
  - `win_by_ko`: +15.0 (preferred win method)
- **PPO overrides:** `ent_coef=0.015`, `lr=5e-4`

#### Counter-Puncher
- **Behavior:** Patient, waits for opponent to commit, punishes mistakes with precise counters.
- **Reward adjustments:**
  - `counter_bonus`: +0.30 (massive bonus for landing hits while opponent is punching)
  - `damage_received`: -0.02 (moderate penalty — stay in range to bait)
  - `step_penalty`: -0.0002 (allow patience)
  - `facing_opponent`: +0.002 (must face to see punches coming)
- **Requires:** `step_info.is_counter` from the JSONL protocol (already implemented in `rl_simulator.ts`)
- **PPO overrides:** `ent_coef=0.02`, `lr=2e-4`

#### Balanced
- **Behavior:** Generalist, adapts to opponent. No strong bias.
- **Reward adjustments:** Base weights only.
- **PPO overrides:** `ent_coef=0.01`, `lr=3e-4`

### 5.3 Training Configuration (per style)

```
Timesteps:      1,000,000 (fine-tune from selfplay_v1)
Opponent pool:  Same as Phase 2 (full self-play pool)
Parallel envs:  4
```

### 5.4 Style Validation (Rock-Paper-Scissors Check)

After training all 4 styles, run a full round-robin (100 matches per pair). Verify that a non-transitive RPS relationship exists:

```
Expected (ideal):      Reality check:
  Aggressive > Balanced   Aggressive should have positive win rate vs Balanced
  Defensive > Aggressive  Defensive should avoid damage and win by ring-out
  Counter > Defensive     Counter should punish defensive's predictable patterns
  Balanced > Counter      Balanced should adapt and not fall for baits
```

If all styles beat all others identically, the reward shaping is too weak. If one style dominates all others, rebalance.

### 5.5 Output

- Checkpoints: `checkpoints/defensive_v1.zip`, `aggressive_v1.zip`, `counter_v1.zip`, `balanced_v1.zip`
- Style matchup matrix: `metrics/style_matchups.json`
- Style comparison chart: `charts/style_rps.png`

---

## 6. Phase 4 (Future) — League & Tournament

Once Phase 3 is done:

- Periodic round-robin tournaments across all checkpoints
- Track ELO evolution over training history
- Generate highlight reels of top matches
- Potential: population-based training (multiple agents training in parallel with interleaved matchmaking)

---

## 7. Key Differences from Old Approach

| Aspect | Old Approach | New Approach |
|---|---|---|
| Primary opponent | Scripted AI (hand-coded rules) | Self-play pool (past policies + random + dummy) |
| Reward | Style-specific shaped rewards from start | Sparse terminal rewards in Phase 2, shaped only in Phase 3 |
| Phase 1 | Movement → Dummy → Scripted | Dummy only (static target) |
| Phase 2 | Style vs scripted (collapsed to rush-down) | Self-play generalist (robust, diverse) |
| Phase 3 | Not reached | Fine-tune styles from self-play base |
| Opponent adapts? | No (scripted is static rules) | Yes (pool includes improving past policies) |
| Overfitting risk | High (overfits to scripted patterns) | Low (self-play pool is diverse) |

---

## 8. Implementation Order

1. **Remove old training artifacts** ✅ (done)
2. **Write this plan** ✅ (this document)
3. **Phase 1: Dummy training script** — `rl_agent/scripts/train_phase1_dummy.py`
4. **Phase 1: Run training & evaluate** — verify agent learns to KO dummy
5. **Phase 2: Self-play infrastructure** — opponent pool, snapshot management, ELO tracker
6. **Phase 2: Self-play training script** — `rl_agent/scripts/train_phase2_selfplay.py`
7. **Phase 2: Run training & monitor ELO** — verify improvement
8. **Phase 3: Style fine-tuning scripts** — `rl_agent/scripts/train_phase3_styles.py`
9. **Phase 3: Run & validate RPS triangle**
10. **Phase 4: Tournament infrastructure** (deferred)

---

## 9. File Changes Needed

### New files to create:
- `rl_agent/scripts/train_phase1_dummy.py`
- `rl_agent/scripts/train_phase2_selfplay.py`
- `rl_agent/scripts/train_phase3_styles.py`
- `rl_agent/src/training/opponent_pool.py` — Pool management + ELO tracking
- `rl_agent/src/rewards/phase1.py` — Simple dummy rewards
- `rl_agent/src/rewards/phase2.py` — Sparse terminal rewards
- `rl_agent/src/rewards/phase3.py` — Style-specific shaped rewards

### Existing files to modify:
- `rl_agent/pyproject.toml` — Remove old `[project.scripts]`, add new ones
- `rl_agent/src/envs/boxing_env.py` — Ensure opponent_policy="idle" works, verify counter info
- `simulation/src/lib/server/rl_simulator.ts` — Already has `is_counter` stepInfo ✅
