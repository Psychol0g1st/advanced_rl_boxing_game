# RL Agent Module

Python-based reinforcement learning training pipeline for the 2D boxing arena.

## Status: Phase 1 Complete ✅ → Phase 2 Ready 🔄

### What's Working

| Component | Status |
|-----------|--------|
| `BoxingEnv` (Gymnasium wrapper) | ✅ Smoke-tested |
| JSONL protocol bridge (TS↔Python) | ✅ Stable |
| Recording & chart generation | ✅ For presentations |
| Phase 1 — Movement training (500K) | ✅ ~13 ep reward |
| Phase 1 — Dummy training (500K) | ✅ ~12.9 ep reward |
| Phase 1 — Scripted opponent (1M) | ✅ ~12.9 ep reward, head KO in ~103 ticks |
| Phase 2 — Style training | 🔄 Ready to run |
| Phase 3 — Self-play league | 📋 Planned |

## Quick Start

**Phase 1 complete!** The `basic_v1` model wins by head KO in ~103 ticks (~1.7s) against scripted opponent.

```bash
cd rl_agent

# Install dependencies
uv sync

# Phase 1 training (all stages)
uv run python scripts/train_basic.py --stage all

# Or run individual stages
uv run python scripts/train_basic.py --stage movement
uv run python scripts/train_basic.py --stage dummy
uv run python scripts/train_basic.py --stage scripted

# View training progress
tensorboard --logdir logs/

# Record demo episodes for presentation
uv run python scripts/train_basic.py --stage scripted --record-demos

# Phase 2: Style-specific training (next)
uv run python scripts/train_styles.py --style aggressive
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
