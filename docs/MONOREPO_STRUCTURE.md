# RL Boxing Arena — Monorepo Structure

This document describes the monorepo layout and the responsibilities of each module.

## Root Structure

```text
rl-boxing-arena/
├── data/                       # Configs, fighter parameters, training logs
├── simulation/                 # SvelteKit + Babylon.js 2D arena
├── rl_agent/                   # RL training module placeholder (Python)
├── docs/                       # Documentation
├── tools/                      # Repo-level helper scripts (future)
├── .pi/                        # Pi agent project settings
├── .node-version               # Required Node.js version
├── .gitignore
├── AGENTS.md                   # Pi agent project context
└── README.md
```

## `data/`

```text
data/
├── fighter_config.json         # Fighter physics and gameplay parameters
├── ring_config.json            # Ring dimensions and rules
└── training_logs/              # Episode logs, metrics, replays (future)
```

Responsibilities:

- Source of truth for all game parameters (fighter size, speed, punch range, health, stamina)
- Version-controlled config files for reproducible training runs
- Future: replay storage, tournament results, ELO ratings

## `simulation/`

```text
simulation/
├── package.json
├── .node-version
├── pnpm-workspace.yaml
├── svelte.config.js
├── vite.config.ts
├── tsconfig.json
├── src/
│   ├── app.css
│   ├── app.html
│   ├── lib/
│   │   ├── components/
│   │   │   ├── SceneCanvas.svelte       # Babylon.js 2D arena canvas
│   │   │   └── ui/                      # shadcn-svelte generated UI components
│   │   ├── server/
│   │   │   └── rl_simulator.ts          # Headless simulation core (Node.js)
│   │   ├── arena/                       # 2D fight simulation core (future)
│   │   │   ├── FightEnv.ts
│   │   │   ├── Fighter.ts
│   │   │   ├── Physics.ts
│   │   │   └── Rewards.ts
│   │   ├── render/                      # Babylon.js renderer overlay (future)
│   │   │   └── BabylonRenderer.ts
│   │   ├── types.ts
│   │   └── utils.ts
│   └── routes/
│       ├── +layout.svelte
│       └── +page.svelte
└── build/                               # SvelteKit build output (gitignored)
```

Responsibilities:

- SvelteKit UI and Node adapter backend
- shadcn-svelte component layer for the entire frontend surface
- Babylon.js top-down 2D renderer (procedural circle meshes, orthographic camera)
- Custom 2D physics engine (circle collision, inertia, damping)
- Headless `NullEngine` or pure TypeScript RL simulator with step/reset API
- Fighter state machine, punch system, health/stamina, ring-out detection

## `rl_agent/`

Placeholder module for the Python RL training component. The current PoC focuses on the TypeScript simulation core. Once the environment API is stable, a Python bridge (WebSocket, gRPC, or file-based) will connect Stable-Baselines3 / RLlib to the headless simulator.

## `docs/`

```text
docs/
├── PROJECT.MD                    # Full game design specification
├── ARCHITECTURE.md               # System architecture and runtime modes
├── MONOREPO_STRUCTURE.md       # This file
├── VISUAL_DESIGN.md            # 2D rendering style guide
└── implementation/
    └── 01_environment_basics.md  # Development task breakdowns
```

## `tools/`

Future home for repo-level helper scripts (e.g., batch replay exporters, model converters, data analysis notebooks).

## `.pi/`

```text
.pi/
├── settings.json               # Project-local pi settings
└── sessions/                     # Saved pi sessions (gitignored)
```
