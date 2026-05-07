# Development Task: 2D Boxing Arena Environment and Frontend (PoC)

## 1. Task Context and Goal

Build a top-down 2D combat arena that serves both human users (visual browser mode) and an AI agent (headless mode with an API). The simulation core uses custom 2D math; Babylon.js is for rendering only.

## 2. Technology Stack

- **Runtime:** Node.js v24 (LTS)
- **Framework:** SvelteKit (Svelte 5). Target: `@sveltejs/adapter-node` for dedicated server-side.
- **UI Component Library:** Official **shadcn-svelte** components on Tailwind CSS v4.
- **Renderer:** Babylon.js (v8+) — 2D orthographic top-down view, procedural circle meshes.
- **Physics:** Custom 2D math (NO external physics engine). Circle collision, inertia, damping.

## 3. Architecture and Responsibilities

The system must serve three pillars within a single codebase:

### 3.1. Simulation Core (TypeScript — headless-capable)

- Implement `FightEnv.ts` with `reset()`, `step()`, and `getState()` methods.
- Implement `Fighter.ts` with body, head, left/right fist state machines.
- Implement `Physics.ts` with 2D movement, rotation, collision, and damping.
- All logic must be pure TypeScript with no Babylon.js dependency.

### 3.2. Headed Mode (Manual UI — SvelteKit Frontend)

- Develop a visual Svelte component (`SceneCanvas.svelte`) that initialises Babylon.js with an orthographic top-down camera.
- **UI Integration:** Build a clean layout with **shadcn-svelte** components (cards, badges, buttons).
- **Capability:** The user can reset the fight, pause, and control one fighter with keyboard (WASD + Q/E for punches). The other fighter runs a scripted or random policy.
- Render fighters as procedural circle meshes (body, head, fists) with the color palette from `docs/VISUAL_DESIGN.md`.
- Display status bars (health, stamina) as GUI overlays or DOM elements.

### 3.3. Headless Mode (RL API — Node.js Server)

- Write a dedicated TypeScript script (`src/lib/server/rl_simulator.ts`) that runs the pure `FightEnv` with no rendering.
- Expose a step API: accept actions for both fighters, return observations, rewards, done flag, and info.
- Future: wrap this into a WebSocket or gRPC server for Python agents.

---

## 4. Acceptance Criteria (Definition of Done)

### Simulation Core Test
- [ ] `FightEnv.reset()` places two fighters near the center on opposite sides, facing each other, with full health and stamina.
- [ ] `FightEnv.step([Action, Action])` advances physics by one fixed tick (`dt = 1/60`).
- [ ] Fighters cannot pass through each other (body circle collision resolves overlap).
- [ ] Fighters cannot leave the ring without triggering `done = true` with `reason = "ring_out"`.

### Punch System Test
- [ ] `PunchLeft` and `PunchRight` actions trigger fist extension / retraction / cooldown.
- [ ] Active fists detect collision with opponent head or body.
- [ ] Head hit reduces `headCurrent` and applies stun.
- [ ] Body hit reduces `bodyCurrent` and stamina.
- [ ] KO is triggered when `headCurrent <= 0` or `bodyCurrent <= 0`.

### Headed Mode (Browser) Test
- [ ] The SvelteKit app opens with **shadcn-svelte** components and the 2D canvas loads without errors.
- [ ] The ring and both fighters are visible as colored circles.
- [ ] Keyboard controls move and rotate the blue fighter; punches animate the fist circles.
- [ ] Status bars (health, stamina) update in real time.

### Headless Mode (RL API) Test
- [ ] The headless simulator script starts without errors from the terminal.
- [ ] A simple test client can call `reset()` and receive valid observation vectors for both fighters.
- [ ] A sequence of `step()` calls produces deterministic state transitions.
- [ ] Terminal conditions (ring-out, head KO, body KO, timeout) are reported correctly.
