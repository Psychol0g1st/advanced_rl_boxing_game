# RL Agent Module

Python-based reinforcement learning training pipeline for the 2D boxing arena.

## Status: Planning Phase 📋

Old training approach (scripted opponent curriculum + style reward shaping) has been removed.
New three-phase training plan is documented in `../docs/TRAINING_PLAN.md`.

## Quick Start

```bash
cd rl_agent

# Install dependencies
uv sync

# Run the BoxingEnv smoke test
uv run python src/envs/boxing_env.py

# Start inference server (for web UI)
uv run python src/inference_server.py
```

## Project Structure

```text
rl_agent/
├── pyproject.toml              # Dependencies
├── src/
│   ├── envs/
│   │   └── boxing_env.py       # Gymnasium wrapper around TS FightEnv
│   ├── inference_server.py     # FastAPI inference server for web UI
│   ├── rewards/                # (to be implemented)
│   ├── training/               # (to be implemented)
│   └── utils/                  # (to be implemented)
└── scripts/                    # (to be implemented)
```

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

## Training Plan

See [docs/TRAINING_PLAN.md](../docs/TRAINING_PLAN.md) for the full specification.

### Phases:
1. **Dummy Training** — Basic motor skills against static target
2. **Self-Play** — Robust fighting via pool of past policies
3. **Style Fine-Tuning** — Specialized archetypes from self-play base

## Development

```bash
# Lint
uv run ruff check src/

# Format
uv run ruff format src/

# Type check
uv run mypy src/
```
