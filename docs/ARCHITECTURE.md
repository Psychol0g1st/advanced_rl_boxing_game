# RL Boxing Arena — Architecture and Specification

## 1. Project Goal

Build a top-down 2D combat arena that is simultaneously:

- A **playable browser prototype** for visual debugging and human-vs-human or human-vs-AI matches.
- A **headless RL training environment** capable of running thousands of episodes per hour without a GPU renderer.

The simulation core is pure TypeScript with custom 2D math. Babylon.js is used only for visualisation.

## 2. Technology Stack

### Simulation & Rendering

- **Runtime:** Node.js `24.x`
- **Framework:** SvelteKit + `@sveltejs/adapter-node`
- **Renderer:** Babylon.js (orthographic top-down 2D scene)
- **Physics:** Custom 2D circle collision, inertia, damping (no external physics engine)
- **UI Components:** shadcn-svelte on Tailwind CSS v4

### Data & Configuration

- **Catalog / Configs:** JSON files in `data/`
- **Optional persistence:** SQLite if needed for training logs or replay storage

### RL Bridge

- **Protocol:** Direct in-process API (TypeScript) or WebSocket / gRPC for Python agents
- **Format:** JSON state frames + action commands

## 3. Data-Driven Configuration

All fighter parameters, ring dimensions, and physics constants live in versioned JSON config files under `data/`.

Example:

```ts
// data/fighter_config.json
{
  "bodyRadius": 32,
  "headRadius": 19,
  "fistRadius": 10,
  "headOffset": 27,
  "maxSpeed": 180,
  "maxAngularSpeed": 5,
  "punchLength": 58,
  "punchExtendTicks": 8,
  "punchCooldownTicks": 6
}
```

This keeps the simulation deterministic and makes A/B testing hyperparameters easy.

## 4. Runtime Modes

### Headed Mode (Browser)

- SvelteKit UI with the 2D arena canvas
- Babylon.js renders fighters as procedural circle meshes
- Orthographic camera looking straight down the Y axis
- Status bars (health, stamina) rendered as GUI overlays or DOM elements
- Human can control one fighter with keyboard; the other runs a scripted or trained policy

### Headless Mode (RL Server)

- Standalone TypeScript script (`simulation/src/lib/server/rl_simulator.ts` or equivalent)
- No Babylon.js rendering; pure math simulation
- Exposes a step API: `reset() → observations` and `step(actions) → observations, rewards, done, info`
- Can run inside Node.js or be bridged to a Python process via WebSocket / gRPC

## 5. Simulation Core Design

### Separation of Concerns

```text
/src/sim/
  FightEnv.ts       — episode lifecycle, reset, step, terminal checks
  Fighter.ts        — fighter state, fist state, health/stamina
  Physics.ts        — movement, rotation, collision, damping
  Rewards.ts        — reward shaping per tick and per episode
/src/render/
  BabylonRenderer.ts — reads FightState, updates meshes
```

The renderer never writes state. It only visualises the output of `FightEnv.getState()`.

### Determinism

- Fixed timestep: `dt = 1/60`
- All RNG seeded for reproducible episodes
- No floating-point physics engine black boxes — every force is explicit in the code

## 6. PoC Scope

The current proof-of-concept targets:

- 2 fighters (Blue vs Red)
- 1 circular ring
- Body + head + left/right fist collision
- Head KO, body KO, ring-out win conditions
- Discrete action space (12 actions)
- Ego-centric 30–35 feature observation vector
- Basic reward shaping (terminal + hit + ring + facing + stamina + anti-stall)

Advanced features (blocking, combos, genetic evolution, memory-table agents) are deferred until basic training works.

## 7. RL Training Architecture

### Layered Approach

```text
┌─────────────────────────────────────┐
│  Python RL Agent (PPO / SB3 / RLlib)│
│  or TypeScript RL implementation    │
└────────────┬────────────────────────┘
             │ WebSocket / gRPC / in-process
┌────────────▼────────────────────────┐
│  TypeScript Headless Simulator      │
│  (FightEnv + custom 2D physics)     │
└────────────┬────────────────────────┘
             │ reads state
┌────────────▼────────────────────────┐
│  Babylon.js Renderer (optional)     │
│  (headed mode only)                 │
└─────────────────────────────────────┘
```

### Training Stages (Curriculum)

1. **Movement only** — learn ring control and pushing (no punching)
2. **Punching dummy** — static/scripted opponent, learn range and facing
3. **Scripted opponent** — simple rule-based AI, learn defence and spacing
4. **Self-play** — pool of past policies to prevent overfitting
5. **Tournament** — evaluate win rate, KO rate, ring-out rate across the policy pool

## 8. Communication API (Headless)

The environment exposes a minimal API:

```ts
class FightEnv {
  reset(seed?: number): Observation[];
  step(actions: [Action, Action]): StepResult;
  getState(): FightState;
  getObservation(fighterIndex: 0 | 1): number[];
}

type StepResult = {
  observations: [number[], number[]];
  rewards: [number, number];
  done: boolean;
  info: {
    winner?: 0 | 1;
    reason?: "ring_out" | "head_ko" | "body_ko" | "timeout";
    tick: number;
  };
};
```

This API is consumed directly in TypeScript or wrapped into a Gymnasium `Env` on the Python side.
