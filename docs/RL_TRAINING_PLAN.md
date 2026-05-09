# RL Boxing — Training Plan: From Basic Skills to Fighting Styles

> **Goal:** Teach RL agents to box with distinct fighting techniques (counter-puncher, aggressive brawler, defensive out-boxer, etc.) and have them learn through curriculum training, self-play, and style-specific reward shaping.

---

## Table of Contents

1. [Current State](#1-current-state)
2. [Research Summary](#2-research-summary)
3. [Phase 0: Python RL Infrastructure](#phase-0-python-rl-infrastructure)
4. [Phase 1: Basic Skill Learning](#phase-1-basic-skill-learning)
5. [Phase 2: Technique & Style Learning](#phase-2-technique--style-learning)
6. [Phase 3: Self-Play & League Training](#phase-3-self-play--league-training)
7. [Phase 4: Testing & Tournament Evaluation](#phase-4-testing--tournament-evaluation)
8. [Phase 5: Fine-Tuning & Fighter Personalities](#phase-5-fine-tuning--fighter-personalities)
9. [Hyperparameter Reference](#9-hyperparameter-reference)
10. [Evaluation Metrics](#10-evaluation-metrics)

---

## 1. Current State

### What's Already Built

| Component | Status | Details |
|-----------|--------|---------|
| `FightEnv` (headless sim) | ✅ Complete | Full 2D physics, punching, health/stamina, ring-out, KO |
| Observation vector | ✅ Complete | 35 ego-centric features, normalized [-1, 1] |
| Discrete action space | ✅ Complete | 13 actions (Idle, Move×4, Turn×2, Punch×2, Combined×4) |
| Reward shaping | ✅ Basic | Terminal + hit + ring + anti-stall rewards |
| Scripted opponent | ✅ Complete | `scriptedAction()` — face opponent, approach, punch, retreat |
| JSONL protocol | ✅ Complete | `rl_simulator.ts` — stdio JSONL for Python bridge |
| Babylon.js renderer | ✅ Complete | Top-down orthographic, replay-capable |
| `rl_agent/` directory | ⚠️ Placeholder | README only, no Python code yet |

### What's Missing for RL Training

- Python Gymnasium environment wrapper
- PPO implementation (or SB3 integration)
- Multi-process vectorized environment runner
- Curriculum training scripts
- Self-play opponent pool
- Style-specific reward modules
- Tournament evaluation framework
- Model checkpointing and logging (TensorBoard / WandB)

---

## 2. Research Summary

Key findings from state-of-the-art combat/fighting RL research:

### 2.1 Hierarchical Skill Learning (RoboStriker, Meta)

The dominant approach is **two-stage**: learn basic motor skills first, then learn competitive strategy.

- **Stage 1 — Skill repertoire:** Train on isolated tasks (hitting a static target, dodging, moving) with dense rewards.
- **Stage 2 — Bout strategy:** Freeze or co-train the skill policy while adding strategic decision-making via self-play.

For our 2D arena, this translates to:
1. Teach the agent to **move, face opponent, punch at correct range** (dense rewards).
2. Layer on **when to punch, when to dodge, when to push** (sparse/strategic rewards).

### 2.2 Multi-Style Learning (MultiCriticAL)

**MultiCriticAL** (OpenReview, 2024) proposes a **single-actor, multi-critic** framework:
- One shared policy network
- Multiple value heads, each trained with a different reward function
- The actor learns to satisfy all critics simultaneously
- At inference time, weight critics differently to produce different play styles

This is directly applicable to creating multiple fighter archetypes from one training run.

**Simpler alternative:** Train separate policies with different reward weightings (validated by 2019 paper — "diversified fighting style by reward shaping").

### 2.3 League-Based Self-Play (RLlib, AlphaStar, OpenAI Five)

Proven approach for competitive games:
- **Main policy:** Current best agent
- **Past policies (History Model Pool):** Snapshots saved periodically
- **Main exploiters:** Trained specifically to beat main policy
- **League exploiters:** Trained against the full league
- Opponents sampled from the pool with configurable probabilities

### 2.4 Counter-Attack & Timing Rewards

From the FightLadder paper:
- **Sparse reward:** +1 win, -1 loss (episode-level)
- **Dense rewards for combat:**
  - Successful hit: +reward proportional to damage
  - Getting hit: -reward
  - Counter-hit (hit opponent during their punch): **bonus multiplier**
  - Dodge (opponent misses): +small reward
  - Perfect dodge + immediate counter: **large bonus**

### 2.5 What We'll Use

For our project, the most practical approach:

| Technique | When | Why |
|-----------|------|-----|
| **Curriculum learning** | Phase 1-2 | Stable, proven, easy to debug |
| **Separate policies per style** | Phase 2-3 | Simpler than MultiCriticAL, more interpretable |
| **Reward shaping for style diversity** | Phase 2 | Direct control over agent behavior |
| **League-based self-play** | Phase 3 | Prevents overfitting, creates robust agents |
| **Tournament evaluation** | Phase 4-5 | Quantitative style-vs-style comparison |

---

## Phase 0: Python RL Infrastructure

**Duration estimate:** 2-3 sessions

### 0.1 Project Structure

```text
rl_agent/
├── pyproject.toml              # uv/pip dependencies
├── requirements.txt            # Fallback
├── README.md
├── src/
│   ├── __init__.py
│   ├── envs/
│   │   ├── __init__.py
│   │   ├── boxing_env.py       # Gymnasium Env wrapping FightEnv via subprocess
│   │   └── boxing_vec_env.py   # Vectorized (SubprocVecEnv) wrapper
│   ├── models/
│   │   ├── __init__.py
│   │   ├── ppo.py              # PPO from scratch (or SB3 wrapper)
│   │   └── networks.py         # Actor-Critic MLP networks
│   ├── training/
│   │   ├── __init__.py
│   │   ├── curriculum.py       # Stage-based training orchestrator
│   │   ├── selfplay.py         # League + opponent pool management
│   │   └── config.py           # Hyperparameter dataclasses
│   ├── rewards/
│   │   ├── __init__.py
│   │   ├── base.py             # Default reward function
│   │   ├── aggressive.py       # Aggressive brawler reward weights
│   │   ├── counter.py          # Counter-puncher reward weights
│   │   ├── defensive.py        # Defensive out-boxer reward weights
│   │   └── balanced.py         # All-rounder
│   ├── evaluation/
│   │   ├── __init__.py
│   │   ├── tournament.py       # Round-robin tournament runner
│   │   └── metrics.py          # Win rate, KO rate, style metrics
│   └── utils/
│       ├── __init__.py
│       ├── logging.py          # TensorBoard / WandB integration
│       └── replay.py           # Save/load fight replays
├── checkpoints/                # Saved model weights
├── logs/                       # TensorBoard logs
└── scripts/
    ├── train_basic.py          # Phase 1 entry point
    ├── train_styles.py         # Phase 2 entry point
    ├── train_selfplay.py       # Phase 3 entry point
    └── evaluate.py             # Tournament evaluation
```

### 0.2 Key Dependencies

```text
gymnasium>=1.0        # Environment API
numpy>=2.0
torch>=2.5            # Neural networks
stable-baselines3>=2.4 # Optional: use SB3 PPO instead of from-scratch
tensorboard>=2.18     # Logging
pyyaml>=6.0           # Config files
```

### 0.3 Environment Bridge Design

The TypeScript `FightEnv` runs as a subprocess via the existing JSONL protocol:

```python
# rl_agent/src/envs/boxing_env.py
import subprocess
import json
import numpy as np
import gymnasium as gym

class BoxingEnv(gym.Env):
    """Gymnasium wrapper around the TypeScript FightEnv via JSONL subprocess."""

    def __init__(self, fighter_index: int = 0, seed: int = 1):
        self.fighter_index = fighter_index
        self.action_space = gym.spaces.Discrete(13)
        self.observation_space = gym.spaces.Box(low=-1, high=1, shape=(35,))
        self._process = None
        self._start_process()

    def _start_process(self):
        self._process = subprocess.Popen(
            ["node", "simulation/src/lib/server/rl_simulator.js", "--stdio"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            text=True, bufsize=1
        )
        # Read hello message
        self._process.stdout.readline()

    def _send_cmd(self, cmd: dict) -> dict:
        self._process.stdin.write(json.dumps(cmd) + "\n")
        self._process.stdin.flush()
        return json.loads(self._process.stdout.readline())

    def reset(self, seed=None, options=None):
        result = self._send_cmd({"cmd": "reset", "seed": seed or 1})
        obs = result["observations"][self.fighter_index]
        return np.array(obs, dtype=np.float32), {}

    def step(self, action):
        # We control one fighter; opponent uses scripted/random/other policy
        actions = [action, 1]  # Second action provided by opponent wrapper
        result = self._send_cmd({"cmd": "step", "actions": actions})
        obs = np.array(result["observations"][self.fighter_index], dtype=np.float32)
        reward = result["rewards"][self.fighter_index]
        terminated = result["done"]
        truncated = False
        info = result["info"]
        return obs, reward, terminated, truncated, info
```

### 0.4 Decision: SB3 vs From-Scratch PPO

| Option | Pros | Cons |
|--------|------|------|
| **Stable-Baselines3** | Battle-tested, well-tuned defaults, callback system | Less control, harder to customize for self-play |
| **From-scratch PPO** | Full control, easier to integrate league logic | More code to write and debug |

**Recommendation:** Start with **Stable-Baselines3** for Phase 0-2. If we need custom league logic that SB3 callbacks can't handle cleanly, refactor to from-scratch in Phase 3.

### 0.5 Sub-tasks

- [ ] Set up `rl_agent/` with `pyproject.toml` and Python packaging
- [ ] Implement `BoxingEnv` (Gymnasium wrapper)
- [ ] Implement `SubprocVecEnv` wrapper for parallel rollouts
- [ ] Compile `rl_simulator.ts` to a standalone JS file for subprocess spawning
- [ ] Smoke test: random agent completes episodes
- [ ] Set up TensorBoard logging

---

## Phase 1: Basic Skill Learning

**Duration estimate:** 3-5 sessions
**Goal:** An agent that can move, face opponent, and punch at appropriate range.

### 1.1 Curriculum Stages

```
Stage A: Movement only (no punching)
  → Learn ring control, staying inside, approaching opponent
  → Reward: ring center proximity + facing opponent

Stage B: Static dummy punching
  → Opponent doesn't move; learn punch range and timing
  → Reward: successful hits, penalize whiffed punches

Stage C: Moving dummy (scripted simple)
  → Opponent moves predictably; learn to track and hit
  → Reward: hits + ring control

Stage D: Scripted opponent (full)
  → Opponent uses scriptedAction(); learn basic defense
  → Reward: full reward function
```

### 1.2 Training Configuration

```python
# Baseline PPO config (SB3-compatible)
config = {
    "policy": "MlpPolicy",
    "learning_rate": 3e-4,
    "n_steps": 2048,           # Rollout buffer size
    "batch_size": 64,
    "n_epochs": 10,
    "gamma": 0.99,
    "gae_lambda": 0.95,
    "clip_range": 0.2,
    "ent_coef": 0.01,          # Entropy bonus for exploration
    "vf_coef": 0.5,
    "max_grad_norm": 0.5,
    "total_timesteps": 2_000_000,  # Per stage
}
```

### 1.3 Reward Function (Base)

```python
def base_reward(prev_obs, obs, info, internals):
    """Default reward used in Phase 1."""
    reward = 0.0

    # Anti-stall: small penalty per step
    reward -= 0.0005

    # Ring control: prefer center
    ring_dist = abs(obs[30])  # ringDistance / ringRadius
    reward -= ring_dist * 0.001

    # Facing opponent
    facing_score = obs[7]  # cos(angleToOpponent), 1 = facing directly
    reward += max(0, facing_score) * 0.0005

    # Hit reward / penalty (calculated from damage delta)
    reward += internals.get("damage_dealt", 0) * 0.03
    reward -= internals.get("damage_received", 0) * 0.02

    # Terminal
    if info.get("winner") == self.fighter_index:
        reward += 10.0
    elif info.get("winner") is not None:
        reward -= 10.0

    return reward
```

### 1.4 Success Criteria (Phase 1)

- Agent achieves >70% win rate against static dummy
- Agent achieves >40% win rate against moving dummy
- Agent achieves >20% win rate against scripted opponent
- Agent doesn't ring itself out in >95% of episodes
- Average episode length > 300 ticks (5 seconds of active fighting)

---

## Phase 2: Technique & Style Learning

**Duration estimate:** 4-6 sessions
**Goal:** Agents that exhibit distinct fighting styles through reward shaping.

### 2.1 Fighter Archetypes & Reward Designs

#### 🥊 Aggressive Brawler ("The Slugger")

High risk, high reward. Gets close, trades punches, favors power over defense.

```python
def aggressive_reward(damage_dealt, damage_received, distance_to_opp, ...):
    reward = base_reward(...)

    # Bonus for close-range hits (distance < 60)
    if damage_dealt > 0 and distance_to_opp < 0.25:  # normalized
        reward += damage_dealt * 0.06  # 2x base hit reward

    # Reduced penalty for taking damage (tolerates trading)
    reward -= damage_received * 0.01  # half the base penalty

    # Bonus for consecutive hits (combo)
    if consecutive_hits >= 2:
        reward += 0.1 * consecutive_hits

    # Heavily penalize backing away (anti-defensive)
    if action == Action.MoveBackward and distance_to_opp < 0.4:
        reward -= 0.005

    return reward
```

#### 🎯 Counter-Puncher ("The Sniper")

Patient, waits for opponent to commit, then punishes mistakes. Values timing and precision.

```python
def counter_reward(damage_dealt, damage_received, opponent_punching, ...):
    reward = base_reward(...)

    # Large bonus for hitting opponent DURING their punch (counter-hit)
    if damage_dealt > 0 and opponent_punching:
        reward += damage_dealt * 0.12  # 4x base hit reward

    # Bonus for dodging (opponent punch misses)
    if opponent_punch_whiffed:
        reward += 0.05

    # Extra bonus for dodge + immediate counter (within 10 ticks)
    if dodge_window_active and damage_dealt > 0:
        reward += 0.3  # "perfect counter" bonus

    # Penalty for trading hits (counter-punchers avoid trades)
    if damage_dealt > 0 and damage_received > 0:
        reward -= 0.1  # strong disincentive

    # Small bonus for maintaining optimal range (not too close, not too far)
    optimal_dist = 0.3  # normalized, ~70 units
    dist_error = abs(distance_to_opp - optimal_dist)
    reward -= dist_error * 0.002

    return reward
```

#### 🛡️ Defensive Out-Boxer ("The Fortress")

Controls distance, uses ring movement, wins by points rather than KO. Focus on not getting hit.

```python
def defensive_reward(damage_dealt, damage_received, ring_position, ...):
    reward = base_reward(...)

    # Heavy penalty for taking head damage
    reward -= damage_received_head * 0.08  # 4x base penalty

    # Bonus for blocking (fist-vs-fist collision)
    if blocked_opponent_punch:
        reward += 0.03

    # Bonus for ring center control (positional dominance)
    reward += (1.0 - ring_dist) * 0.002

    # Bonus for making opponent miss
    if opponent_punch_whiffed:
        reward += 0.02

    # Small bonus for ring-out proximity (pushing opponent to edge)
    opponent_edge_danger = max(0, 1.0 - opp_ring_dist)
    reward += opponent_edge_danger * 0.003

    # Penalty for being cornered (self near edge)
    if ring_dist > 0.7:  # near edge
        reward -= 0.003

    return reward
```

#### ⚖️ Balanced All-Rounder ("The Technician")

Mix of all styles. Adapts to opponent. Good baseline comparison.

```python
def balanced_reward(...):
    # Uses base_reward with all terms at moderate weights
    # No extreme bonuses or penalties
    # Learns to switch tactics based on situation
    return base_reward(...)
```

### 2.2 Training Each Style

Each style is trained separately in Phase 2:

```python
# scripts/train_styles.py
STYLE_CONFIGS = {
    "aggressive": {"reward_fn": aggressive_reward, "ent_coef": 0.015},
    "counter":    {"reward_fn": counter_reward,    "ent_coef": 0.02},
    "defensive":  {"reward_fn": defensive_reward,  "ent_coef": 0.01},
    "balanced":   {"reward_fn": base_reward,       "ent_coef": 0.01},
}

for style_name, cfg in STYLE_CONFIGS.items():
    env = make_vec_env(BoxingEnv, reward_fn=cfg["reward_fn"])
    model = PPO("MlpPolicy", env, ent_coef=cfg["ent_coef"], ...)
    model.learn(total_timesteps=5_000_000)
    model.save(f"checkpoints/{style_name}_v1")
```

### 2.3 Required Environment Enhancements

To support style-specific rewards, the environment must expose:

| Feature | Current Status | Needed |
|---------|---------------|--------|
| Damage dealt/received per step | ❌ Not exposed | ✅ Add to `StepResult.info` |
| Whether opponent is punching | ✅ Via obs[25-28] (fist active) | ✅ Already available |
| Whether opponent punch whiffed | ❌ Not tracked | ✅ Track fist extension without hit |
| Consecutive hits counter | ❌ Not tracked | ✅ Add to env state |
| Block detection (fist-vs-fist) | ❌ Not implemented | ✅ Add to `#resolvePunches` |
| Distance to ring edge | ✅ Via obs[30] | ✅ Already available |

### 2.4 Success Criteria (Phase 2)

- Each style policy displays its intended behavior (verified via replay visualization):
  - Aggressive: Average distance to opponent < 50 units, high punch frequency
  - Counter: >30% of hits are counter-hits, low damage received
  - Defensive: <20% of opponent punches land, high ring-center time
  - Balanced: No extreme stats, adaptive behavior
- Style-vs-style win rates are asymmetric (rock-paper-scissors dynamics)
- All styles beat scripted opponent with >60% win rate

---

## Phase 3: Self-Play & League Training

**Duration estimate:** 5-8 sessions
**Goal:** Robust, non-exploitable agents that improve continuously through self-play.

### 3.1 League Architecture

```
┌──────────────────────────────────────────────────────────┐
│                      OPPONENT POOL                        │
│                                                          │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌────────────┐ │
│  │ Random  │  │Scripted │  │ Main_v1 │  │ Main_v2..vn │ │
│  │ Policy  │  │ Policy  │  │(frozen) │  │  (frozen)   │ │
│  └─────────┘  └─────────┘  └─────────┘  └────────────┘ │
│                                                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │Aggro_v1  │  │Counter_v1│  │Defense_v1│  ...         │
│  └──────────┘  └──────────┘  └──────────┘              │
└──────────────────────────────────────────────────────────┘
         ▲                                    │
         │         sample opponent            │
         │     ┌──────────────────┐           │
         └─────│  MAIN POLICY     │───────────┘
               │  (being trained) │  add snapshot
               └──────────────────┘  when win rate
                                     > threshold
```

### 3.2 League Algorithm (Self-Play PPO)

```python
class SelfPlayLeague:
    def __init__(self):
        self.main_policy: PPO          # Currently training
        self.opponent_pool: list[PPO]  # Frozen snapshots
        self.win_rate_threshold = 0.75
        self.max_pool_size = 15
        self.snapshot_interval = 50_000  # steps between checks

    def sample_opponent(self) -> str:
        """Weighted sampling: 40% current best, 40% past, 20% random/scripted."""
        roll = random.random()
        if roll < 0.4 and len(self.opponent_pool) > 0:
            return random.choice(self.opponent_pool[-3:])  # Recent opponents
        elif roll < 0.8:
            return random.choice(self.opponent_pool) if self.opponent_pool else "scripted"
        else:
            return random.choice(["random", "scripted"])

    def on_training_step(self, win_rate: float):
        if win_rate >= self.win_rate_threshold:
            snapshot = deepcopy(self.main_policy)
            self.opponent_pool.append(snapshot)
            if len(self.opponent_pool) > self.max_pool_size:
                self.opponent_pool.pop(0)  # Remove oldest
            logger.info(f"New snapshot added. Pool size: {len(self.opponent_pool)}")
```

### 3.3 Style-Specific Self-Play

Each style runs its own league:

```python
# 4 parallel training processes, each with its own league
leagues = {
    "aggressive": SelfPlayLeague(style="aggressive"),
    "counter":    SelfPlayLeague(style="counter"),
    "defensive":  SelfPlayLeague(style="defensive"),
    "balanced":   SelfPlayLeague(style="balanced"),
}

# Cross-league play: occasionally pit agents against other styles
if step % 10000 == 0:
    for league in leagues.values():
        league.add_cross_style_opponents(other_leagues)
```

### 3.4 Success Criteria (Phase 3)

- Each league's main policy defeats all its past snapshots with >70% win rate
- Policies don't overfit (win rate against held-out scripted opponent stays high)
- League pool has diversity (different snapshots exhibit different micro-strategies)
- Training is stable (no policy collapse, reward doesn't oscillate wildly)

---

## Phase 4: Testing & Tournament Evaluation

**Duration estimate:** 2-3 sessions
**Goal:** Quantitative comparison of all trained policies.

### 4.1 Tournament Format

```python
class Tournament:
    """Round-robin tournament between all trained policies."""

    def __init__(self, policy_paths: list[str]):
        self.policies = {name: load_policy(path) for name, path in policy_paths.items()}
        self.results = defaultdict(lambda: defaultdict(dict))

    def run(self, matches_per_pair: int = 100):
        for name_a, policy_a in self.policies.items():
            for name_b, policy_b in self.policies.items():
                if name_a >= name_b:
                    continue  # Only A vs B, not B vs A (symmetry via swap)

                wins_a, wins_b, draws = 0, 0, 0
                kos_a, kos_b, ringouts_a, ringouts_b = 0, 0, 0, 0

                for i in range(matches_per_pair):
                    result = self._play_match(policy_a, policy_b, seed=i)
                    if result.winner == 0:
                        wins_a += 1
                        if result.reason == "head_ko" or result.reason == "body_ko":
                            kos_a += 1
                        elif result.reason == "ring_out":
                            ringouts_a += 1
                    elif result.winner == 1:
                        wins_b += 1
                        # ... same for b
                    else:
                        draws += 1

                self.results[name_a][name_b] = {
                    "win_rate_a": wins_a / matches_per_pair,
                    "ko_rate_a": kos_a / matches_per_pair,
                    "ringout_rate_a": ringouts_a / matches_per_pair,
                    # ...
                }
```

### 4.2 Evaluation Metrics

#### Primary Metrics
| Metric | Description |
|--------|-------------|
| **Win rate** | Fraction of matches won |
| **KO rate** | Fraction won by knockout (head or body) |
| **Ring-out rate** | Fraction won by pushing opponent out |
| **Time to win** | Average ticks per victory |

#### Style-Specific Metrics
| Metric | Aggressive | Counter | Defensive |
|--------|-----------|---------|-----------|
| Damage dealt/step | **High** | Medium | Low |
| Damage received/step | High | **Low** | **Low** |
| Counter-hit ratio | Low | **High (>25%)** | Low |
| Avg distance to opponent | **Low (<50)** | Medium (~70) | High (>80) |
| Ring-center occupancy | Medium | Medium | **High (>70%)** |
| Punches thrown/step | **High** | Low | Low |
| Punch accuracy | Medium | **High** | Medium |

### 4.3 Expected Rock-Paper-Scissors Dynamics

```
Aggressive ──beats──▶ Defensive     (pressure overwhelms passive play)
Defensive  ──beats──▶ Counter       (counter-puncher has nothing to counter)
Counter    ──beats──▶ Aggressive    (punishes predictable aggression)
Balanced   ──50/50──▶ All           (no extreme advantage/disadvantage)
```

### 4.4 Success Criteria (Phase 4)

- At least 3 of 4 styles show the expected RPS dynamics
- All styles beat random agent with >95% win rate
- All styles beat scripted agent with >70% win rate
- Style metrics fall within expected ranges for each archetype
- Tournament results are statistically significant (p < 0.05 for key matchups)

---

## Phase 5: Fine-Tuning & Fighter Personalities

**Duration estimate:** 3-5 sessions
**Goal:** Polish agents, create memorable "characters," and optimize for specific scenarios.

### 5.1 Fine-Tuning Techniques

#### 5.1.1 Targeted Scenario Training

Train agents on specific situations they struggle with:

```python
class ScenarioReset(gym.Wrapper):
    """Reset environment into specific tactical scenarios."""

    SCENARIOS = [
        "cornered",           # Agent trapped near ring edge
        "opponent_aggressive", # Opponent rushing in
        "low_stamina",        # Both fighters exhausted
        "close_range",        # Clinch distance
        "opponent_stunned",   # Free damage opportunity
    ]

    def reset(self, **kwargs):
        scenario = random.choice(self.SCENARIOS)
        self.env._send_cmd({"cmd": "scenario_reset", "scenario": scenario})
        return self.env._get_obs()
```

#### 5.1.2 Adaptive Difficulty

```python
class AdaptiveOpponent(gym.Wrapper):
    """Automatically swaps opponents based on agent performance."""

    def __init__(self, env, opponent_pool):
        super().__init__(env)
        self.opponent_pool = opponent_pool
        self.recent_wins = deque(maxlen=20)
        self.current_opponent_idx = 0

    def step(self, action):
        obs, reward, term, trunc, info = self.env.step(action)
        if term:
            self.recent_wins.append(info.get("winner") == 0)
            win_rate = sum(self.recent_wins) / len(self.recent_wins)

            if win_rate > 0.7:
                self.current_opponent_idx = min(
                    self.current_opponent_idx + 1,
                    len(self.opponent_pool) - 1
                )
            elif win_rate < 0.3:
                self.current_opponent_idx = max(self.current_opponent_idx - 1, 0)

            self._swap_opponent(self.opponent_pool[self.current_opponent_idx])
        return obs, reward, term, trunc, info
```

### 5.2 Fighter Personalities

Create named "characters" by combining base style with fine-tuned quirks:

```yaml
# data/fighter_personalities.yaml
fighters:
  - name: "Iron Mike"
    base_style: aggressive
    quirks:
      head_hunting: 0.8       # 80% of punches aimed at head
      finisher_instinct: 0.9  # Goes extra aggressive when opponent stunned
      gas_tank: 0.6           # Below average stamina management

  - name: "Mayweather"
    base_style: defensive
    quirks:
      shoulder_roll: 0.7      # Better at blocking left punches
      ring_iq: 0.9            # Excellent ring position awareness
      potshot_accuracy: 0.8   # High accuracy on rare punches

  - name: "Prince Naseem"
    base_style: counter
    quirks:
      showboat_dodges: 0.7    # More likely to dodge with flair
      knockout_power: 0.9     # Counter hits deal extra damage
      chin: 0.5               # Below average head durability

  - name: "The Professor"
    base_style: balanced
    quirks:
      adaptability: 0.9       # Switches tactics mid-fight
      stamina_management: 0.9 # Excellent energy conservation
      body_work: 0.6          # Prefers body shots early
```

Quirks are implemented by adjusting:
- Reward function weights (train from scratch with modified rewards)
- Or network output biases (post-hoc tuning of existing policy)
- Or opponent-specific parameters (different punch force, damage multipliers)

### 5.3 Success Criteria (Phase 5)

- Each personality has a distinct "signature" visible in replays
- Personalities are balanced (no single fighter dominates all matchups)
- Human playtesters can identify the style from watching 2-3 fights
- Agents perform well under varied conditions (stamina drain, ring pressure)

---

## 9. Hyperparameter Reference

### PPO Hyperparameters

```python
PPO_DEFAULT = {
    # Network
    "policy": "MlpPolicy",
    "net_arch": {"pi": [256, 256], "vf": [256, 256]},

    # Optimization
    "learning_rate": 3e-4,
    "n_steps": 2048,
    "batch_size": 64,
    "n_epochs": 10,
    "gamma": 0.99,
    "gae_lambda": 0.95,
    "clip_range": 0.2,
    "clip_range_vf": None,
    "normalize_advantage": True,
    "ent_coef": 0.01,
    "vf_coef": 0.5,
    "max_grad_norm": 0.5,

    # Resources
    "device": "auto",
    "verbose": 1,
}

# Style-specific adjustments
STYLE_HPARAMS = {
    "aggressive": {"ent_coef": 0.015, "learning_rate": 5e-4},
    "counter":    {"ent_coef": 0.02,  "learning_rate": 2e-4},
    "defensive":  {"ent_coef": 0.008, "learning_rate": 2e-4},
    "balanced":   {"ent_coef": 0.01,  "learning_rate": 3e-4},
}
```

### Environment Parameters

```python
ENV_CONFIG = {
    "max_episode_ticks": 3600,  # 60 seconds
    "parallel_envs": 8,          # Number of parallel environments
    "opponent_swap_freq": 50,    # Episodes before opponent change
}
```

---

## 10. Evaluation Metrics

### 10.1 Combat Metrics (per episode)

```python
@dataclass
class FightMetrics:
    # Win/loss
    winner: int | None               # 0, 1, or None (draw)
    win_reason: str | None            # "head_ko", "body_ko", "ring_out", "timeout"
    episode_length: int               # ticks

    # Damage
    damage_dealt: float
    damage_received: float
    head_hits_landed: int
    body_hits_landed: int
    head_hits_received: int
    body_hits_received: int

    # Style indicators
    punches_thrown: int
    punches_landed: int
    punch_accuracy: float             # landed / thrown
    counter_hits: int                 # hits while opponent was punching
    blocks: int                       # fist-vs-fist blocks
    dodges: int                       # opponent punches that missed

    # Movement
    avg_distance_to_opponent: float
    avg_ring_position: float          # 0 = center, 1 = edge
    time_spent_cornered: int          # ticks near ring edge
    time_spent_advancing: int         # ticks moving forward
    time_spent_retreating: int        # ticks moving backward

    # Resources
    avg_stamina: float
    times_exhausted: int              # stamina dropped below 20%
```

### 10.2 Training Monitoring (TensorBoard)

```yaml
scalars:
  - rollout/ep_rew_mean           # Average episode reward
  - rollout/ep_len_mean           # Average episode length
  - train/learning_rate           # Current learning rate
  - train/entropy                 # Policy entropy (exploration)
  - train/policy_gradient_loss    # Actor loss
  - train/value_loss              # Critic loss
  - train/approx_kl               # KL divergence (should stay small)
  - train/clip_fraction           # Fraction of clipped PPO updates
  - custom/win_rate               # Sliding window win rate
  - custom/ko_rate                # Knockout rate
  - custom/damage_per_step        # Average damage dealt per step

histograms:
  - train/policy_histogram        # Action distribution over time
```

### 10.3 Style Validation Checks

After training each style, verify:

```python
def validate_style(policy, style_name: str) -> dict[str, bool]:
    """Run test episodes and check if behavior matches style definition."""
    metrics = collect_metrics(policy, n_episodes=100)

    checks = {}
    if style_name == "aggressive":
        checks["close_range"] = metrics.avg_distance_to_opponent < 55
        checks["high_punch_rate"] = metrics.punches_thrown / metrics.episode_length > 0.08
        checks["high_damage_both"] = metrics.damage_received > 0  # Takes damage
    elif style_name == "counter":
        checks["counter_ratio"] = metrics.counter_hits / max(1, metrics.punches_landed) > 0.25
        checks["low_damage_received"] = metrics.damage_received < metrics.damage_dealt * 0.5
    elif style_name == "defensive":
        checks["low_hit_rate_against"] = metrics.punches_landed / max(1, metrics.punches_thrown) < 0.15  # opponent accuracy
        checks["center_control"] = metrics.avg_ring_position < 0.35
    # ...

    return checks
```

---

## Appendix A: Quick-Start Commands

```bash
# Phase 0: Setup
cd rl_agent
uv sync                          # Install dependencies
pnpm --filter simulation build   # Build TS sim to JS

# Phase 1: Basic training
uv run scripts/train_basic.py --stage movement
uv run scripts/train_basic.py --stage dummy
uv run scripts/train_basic.py --stage full

# Phase 2: Style training
uv run scripts/train_styles.py --style aggressive
uv run scripts/train_styles.py --style counter
uv run scripts/train_styles.py --style defensive
uv run scripts/train_styles.py --style balanced

# Phase 3: Self-play
uv run scripts/train_selfplay.py --style aggressive --league
uv run scripts/train_selfplay.py --style counter --league

# Phase 4: Evaluation
uv run scripts/evaluate.py --tournament --matches 500

# Phase 5: Fine-tuning
uv run scripts/train_styles.py --style aggressive --fine-tune --scenarios
```

## Appendix B: File Manifest (What Needs to Be Created)

| File | Phase | Priority |
|------|-------|----------|
| `rl_agent/pyproject.toml` | 0 | P0 |
| `rl_agent/src/envs/boxing_env.py` | 0 | P0 |
| `rl_agent/src/envs/boxing_vec_env.py` | 0 | P0 |
| `rl_agent/src/rewards/base.py` | 0-1 | P0 |
| `rl_agent/src/rewards/aggressive.py` | 2 | P1 |
| `rl_agent/src/rewards/counter.py` | 2 | P1 |
| `rl_agent/src/rewards/defensive.py` | 2 | P1 |
| `rl_agent/src/rewards/balanced.py` | 2 | P1 |
| `rl_agent/src/training/config.py` | 0 | P0 |
| `rl_agent/src/training/curriculum.py` | 1 | P1 |
| `rl_agent/src/training/selfplay.py` | 3 | P2 |
| `rl_agent/src/evaluation/tournament.py` | 4 | P2 |
| `rl_agent/src/evaluation/metrics.py` | 4 | P2 |
| `rl_agent/scripts/train_basic.py` | 1 | P0 |
| `rl_agent/scripts/train_styles.py` | 2 | P1 |
| `rl_agent/scripts/train_selfplay.py` | 3 | P2 |
| `rl_agent/scripts/evaluate.py` | 4 | P2 |

## Appendix C: Simulation Enhancements Needed

| Enhancement | Phase | Description |
|-------------|-------|-------------|
| Damage tracking in `StepResult.info` | 1 | Expose `damage_dealt`, `damage_received` per fighter |
| Whiff tracking | 2 | Track when punch extends fully without hitting |
| Fist-vs-fist block detection | 2 | Active fist collides with opponent active fist |
| Consecutive hit counter | 2 | Reset on miss or timeout |
| Scenario reset positions | 5 | Place fighters in specific tactical situations |
| `scenario_reset` JSONL command | 5 | New protocol command for `rl_simulator.ts` |
