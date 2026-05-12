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

## Headed Training (Live Visualization)

Watch the training process in real-time in your browser:

```bash
# Terminal 1: Start the SvelteKit dev server
cd simulation
pnpm dev

# Terminal 2: Run training with --headed flag
cd rl_agent
uv run train-phase1 --headed

# Terminal 3: Open in browser
#   http://localhost:5173/training?port=8765
```

For **parallel training visualization** with SubprocVecEnv, multiple envs
are automatically shown on different WebSocket ports:

```bash
# 8 parallel envs → first 4 are visible
uv run train-phase2 --headed --ws-port 8765
# Browser: http://localhost:5173/training?port=8765,8766,8767,8768
```

The training script prints the URL with the correct ports when `--headed` is used.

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
Python (Gymnasium)          TypeScript (Node.js)        Browser
┌─────────────────┐     ┌──────────────────────┐    ┌─────────────────┐
│  BoxingEnv      │─JSONL─▶ rl_simulator.ts     │─WS─▶│  /training page  │
│  (subprocess)   │◀─proto──│  ┌────────────────┐ │    │  Babylon.js      │
│                 │     │  │  FightEnv        │ │    │  renderer        │
│  PPO / SB3      │     │  │  (2D physics)   │ │    │  (real-time)     │
│  training loop  │     │  └────────────────┘ │    └─────────────────┘
└─────────────────┘     └──────────────────────┘
       │                        │
       │ ──headed flag          │ --ws-port=8765
       │ (enables ws_port)      │ (WebSocket server)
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
