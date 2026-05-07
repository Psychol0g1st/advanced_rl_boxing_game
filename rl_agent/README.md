# RL Agent Module

This module is a placeholder for the Python-based reinforcement learning training pipeline.

## Purpose

- Train policies (e.g., PPO, A2C) on the 2D boxing arena environment.
- Evaluate trained agents against scripted, random, and past-policy opponents.
- Run tournament-style evaluation to track win rate, KO rate, and ring-out rate.

## Planned Stack

- **Python 3.11+**
- **Stable-Baselines3** or **RLlib** for PPO / self-play training
- **Gymnasium** wrapper around the TypeScript `FightEnv` API
- **Bridge options:** WebSocket, gRPC, or file-based batch replay

## Current Status

The TypeScript simulation core in `simulation/` is being built first.
Once the `FightEnv` API is stable, this module will receive:

1. A `gymnasium` environment wrapper.
2. A WebSocket client that connects to the headless simulator.
3. Curriculum training scripts (movement → punching dummy → scripted opponent → self-play).
4. Tournament evaluation and logging.

## Folder Structure (Future)

```text
rl_agent/
├── README.md
├── requirements.txt
├── src/
│   ├── envs/
│   │   └── boxing_env.py         # Gymnasium wrapper
│   ├── policies/
│   │   └── ppo_selfplay.py
│   ├── evaluation/
│   │   └── tournament.py
│   └── training/
│       ├── curriculum.py
│       └── config.yaml
└── models/                       # Saved policy checkpoints
```
