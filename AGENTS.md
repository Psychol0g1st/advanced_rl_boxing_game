# RL Boxing Arena — Agent Context

## Project Overview

This is a **top-down 2D boxing / sumo combat arena** for reinforcement learning (RL).
Two circular fighters (Blue and Red) compete inside a ring to either:
- Push the opponent outside the ring (sumo win), or
- Knock the opponent out via head/body punches (boxing KO).

The project is built as a **playable prototype + trainable RL environment**.
The simulation core runs headless in TypeScript; a Babylon.js renderer visualizes fights.

## Tech Stack

- **Runtime:** Node.js `24.x`
- **Framework:** SvelteKit + `@sveltejs/adapter-node`
- **Renderer:** Babylon.js (2D orthographic top-down, NOT 3D perspective)
- **Physics:** Custom 2D math (NO Havok). Circle collision, inertia, damping.
- **UI Components:** shadcn-svelte on Tailwind CSS v4
- **Language:** TypeScript throughout, English everywhere
- **Package Manager:** pnpm
- **RL Agent:** Placeholder for Python / RLlib / Stable-Baselines3 (or TS impl)

## Monorepo Layout

```text
simulation/      SvelteKit app: 2D arena renderer + headless sim server
rl_agent/        RL training module (currently placeholder)
docs/            Game design spec, architecture, visual design, tasks
data/            Configs, catalog data, training logs ( evolving )
tools/           Repo-level helper scripts
```

## Key Design Rules

1. **Simulation is 2D.** All physics (movement, collision, punching) uses custom 2D math. Babylon.js is for rendering only.
2. **Headless-first.** The sim core must run without any rendering (NullEngine or plain TS). The renderer is a thin overlay that reads `FightState`.
3. **Ego-centric observations.** Each fighter sees the world relative to itself (angles, distances, velocities).
4. **Discrete action space.** One action per step: Idle, Move*, Turn*, PunchLeft, PunchRight, and combined move+turn actions.
5. **All docs and code in English.** The previous project was Hungarian; this repo is fully migrated.

## Specs

- Full game design: `docs/PROJECT.MD`
- Architecture: `docs/ARCHITECTURE.md`
- Monorepo structure: `docs/MONOREPO_STRUCTURE.md`
- Visual design: `docs/VISUAL_DESIGN.md`

## Current State (Migration In Progress)

This repo was cloned from a 3D furniture configurator PoC. The old code (Havok physics, .glb socket parsing, SQLite catalog) still exists in `simulation/src/` but will be gradually replaced with the 2D fight simulation.
Do not build on top of the old furniture configurator logic.
