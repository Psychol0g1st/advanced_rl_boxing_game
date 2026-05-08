# RL Boxing Arena

A top-down 2D boxing / sumo combat environment for reinforcement learning, built with SvelteKit and Babylon.js.

## What is this?

Two circular fighters — Blue and Red — face off inside a circular ring. They can punch, push, dodge, and maneuver. The goal is either to knock the opponent out (head or body KO) or push them outside the ring (sumo-style ring-out).

The project serves dual purposes:

- **Playable prototype:** Watch fights in the browser with real-time 2D rendering.
- **Trainable RL environment:** Run headless episodes at high speed and stream observations / rewards to an RL agent.

## Tech Stack

- **Runtime:** Node.js `24.15.0`
- **Framework:** SvelteKit (`@sveltejs/adapter-node`)
- **Renderer:** Babylon.js (2D orthographic top-down view)
- **Physics:** Custom 2D math (circles, inertia, damping — no Havok)
- **UI:** shadcn-svelte components on Tailwind CSS v4
- **Package Manager:** pnpm
- **RL Agent:** Python module placeholder (Stable-Baselines3 / RLlib planned)

## Requirements

- Node.js `24.15.0` (see `.node-version`)
- `pnpm`

## First Time Setup

```bash
cd simulation
pnpm install
```

## Running

### Developer UI (browser visualization)

```bash
cd simulation
pnpm dev
```

Opens the SvelteKit app with the 2D arena canvas.

Keyboard controls:

- Blue: `W/S` move, `A/D` turn, `Z/C` strafe, `Q/E` punch.
- Red: arrow keys move/turn, `,/.` strafe, `N/M` punch.

The UI can also switch Red to a scripted policy for quick human-vs-bot testing.

### Headless RL Simulator

```bash
cd simulation
pnpm rl:headless
```

Runs a deterministic headless smoke test using the pure TypeScript `FightEnv`.

For RL agents, use the JSONL stdio protocol:

```bash
cd simulation
pnpm --silent rl:headless -- --stdio
# then send lines like:
# {"cmd":"reset","seed":42}
# {"cmd":"step","actions":[1,7]}
```

For strict clients, launching `./node_modules/.bin/tsx src/lib/server/rl_simulator.ts --stdio` avoids package-manager log lines entirely.

The SvelteKit server also exposes REST endpoints:

- `POST /api/rl/reset` with `{ "sessionId": "trainer-1", "seed": 42 }`
- `POST /api/rl/step` with `{ "sessionId": "trainer-1", "actions": [1, 7], "autoReset": true }`
- `GET /api/rl/state?sessionId=trainer-1`

## Repository Structure

```text
data/                # Configs, fighter parameter sets, training logs
simulation/          # SvelteKit + Babylon.js 2D arena (renderer + sim)
rl_agent/            # Python RL training module (placeholder)
docs/                # Game design, architecture, visual design, tasks
tools/               # Helper scripts (e.g., generate test data)
```

## Implemented Basics (PoC)

- SvelteKit UI with shadcn-svelte components
- Top-down orthographic Babylon.js canvas
- Custom 2D physics engine (fighter movement, rotation, collision)
- Punch system (extend / retract / cooldown phases)
- Health, stamina, and stun mechanics
- Ring-out detection
- Headless simulation runner
- Ego-centric observation vectors for RL
- Discrete action space (movement, turning, punching)

## Documentation

| Document | Purpose |
|---|---|
| `docs/PROJECT.MD` | Full game design specification (fighters, physics, actions, rewards, training plan) |
| `docs/ARCHITECTURE.md` | System architecture and runtime modes |
| `docs/MONOREPO_STRUCTURE.md` | Folder structure and module responsibilities |
| `docs/VISUAL_DESIGN.md` | 2D rendering style, colors, status bars |
| `docs/implementation/` | Development task breakdowns |

## Roadmap

1. **Environment Core** — 2D physics, fighter state machine, punch system
2. **Renderer** — Procedural Babylon.js circles, status bars, orthographic camera
3. **Random & Scripted Agents** — Baseline opponents for curriculum training
4. **RL Wrapper** — Gymnasium-like API around the TypeScript sim (or Python bridge)
5. **Self-Play Training** — PPO with a pool of past policies
6. **Tournament Evaluation** — Win rate, KO rate, ring-out rate metrics

## License

MIT
