import type { Action, StepResult, Observation } from '../types.js';

// TODO: Replace with real FightEnv once simulation core is implemented.
// This stub exposes the same API shape so the RL bridge can be built early.

class StubFightEnv {
  tick = 0;
  maxTicks = 3600; // 60 seconds at 60 FPS

  reset(_seed?: number): [Observation, Observation] {
    this.tick = 0;
    return [this.#randomObs(), this.#randomObs()];
  }

  step(_actions: [Action, Action]): StepResult {
    this.tick += 1;
    const done = this.tick >= this.maxTicks;

    return {
      observations: [this.#randomObs(), this.#randomObs()],
      rewards: [0, 0],
      done,
      info: {
        tick: this.tick,
        winner: done ? 0 : undefined,
        reason: done ? 'timeout' : undefined
      }
    };
  }

  #randomObs(): Observation {
    // Placeholder: real observation will be ~30–35 dimensional.
    return new Array(35).fill(0).map(() => Math.random());
  }
}

const env = new StubFightEnv();

// Headless smoke test: run a 10-tick episode.
function smokeTest() {
  console.log('[RL Simulator] Headless stub started');
  const obs = env.reset(42);
  console.log(`[RL Simulator] Reset complete. Obs length: ${obs[0].length}`);

  for (let i = 0; i < 10; i++) {
    const result = env.step([Action.Idle, Action.Idle]);
    console.log(`[RL Simulator] Tick ${result.info.tick} done=${result.done}`);
    if (result.done) break;
  }

  console.log('[RL Simulator] Smoke test complete');
}

smokeTest();

// Future: expose via WebSocket or gRPC here.
// import { WebSocketServer } from 'ws';
// const wss = new WebSocketServer({ port: 8787 });
