# RL Agent Module

Python-based reinforcement learning training pipeline for the 2D boxing arena.

## Status: Phase 0 Complete ✅ → Phase 1 In Progress 🔄

### What's Working

| Component | Status |
|-----------|--------|
| `BoxingEnv` (Gymnasium wrapper) | ✅ Smoke-tested |
| JSONL protocol bridge (TS↔Python) | ✅ Stable |
| Recording & chart generation | ✅ For presentations |
| Phase 1 — Movement training | ✅ Trained & demoed |
| Phase 1 — Dummy training | 🔄 Ready to run |
| Phase 1 — Scripted opponent | 🔄 Ready to run |
| Phase 2 — Style training | 📋 Planned |
| Phase 3 — Self-play league | 📋 Planned |

## Quick Start

```bash
cd rl_agent

# Install dependencies
uv sync

# Run smoke test
uv run python -m envs.boxing_env

# Phase 1: Basic training
uv run python scripts/train_basic.py --stage all

# View training progress
tensorboard --logdir logs/

# Record demo episodes for presentation
uv run python scripts/train_basic.py --stage movement --record-demos
```

## Project Structure

```text
rl_agent/
├── pyproject.toml              # Dependencies
├── src/
│   ├── envs/
│   │   └── boxing_env.py       # Gymnasium wrapper around TS FightEnv
│   ├── rewards/
│   │   └── base.py             # Reward functions & style weight presets
│   ├── training/
│   │   └── config.py           # PPO & curriculum hyperparameters
│   ├── evaluation/             # (Phase 4)
│   └── utils/
│       └── recorder.py         # Recording & chart generation
├── scripts/
│   └── train_basic.py          # Phase 1 curriculum training
├── checkpoints/                # Saved model weights
├── logs/                       # TensorBoard logs
└── recordings/                 # Fight recordings & charts
```

## Recordings for Presentations

Recordings are saved as:
- `recordings/*.json` — Full per-frame FightState history
- `recordings/*.png` — Matplotlib charts showing distance, health, ring position

## Architecture

```text
Python (Gymnasium)          TypeScript (Node.js)
┌─────────────────┐         ┌──────────────────────┐
│  BoxingEnv      │──JSONL──▶  rl_simulator.ts      │
│  (subprocess)   │◀─protocol─│  ┌────────────────┐ │
│                 │         │  │  FightEnv        │ │
│  PPO / SB3      │         │  │  (2D physics)   │ │
│  training loop  │         │  └────────────────┘ │
└─────────────────┘         └──────────────────────┘
```
