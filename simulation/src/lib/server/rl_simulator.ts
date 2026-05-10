import readline from 'node:readline';
import { FightEnv } from '../arena/FightEnv.js';
import { ACTION_NAMES, Action, type FighterHealth, type FightState } from '../types.js';

type ProtocolRequest = {
  cmd?: 'reset' | 'step' | 'state' | 'observation' | 'close' | 'get_recording';
  seed?: number;
  actions?: [number, number];
  fighter?: 0 | 1;
  autoReset?: boolean;
  record?: boolean;
  opponentHealthMult?: number;
};

const env = new FightEnv(1);

// ── Recording state ──────────────────────────────────
let recording: FightState[] = [];
let isRecording = false;

// ── Per-step damage tracking ─────────────────────────
let prevHealth: [FighterHealth, FighterHealth] | null = null;

function capturePrevHealth() {
  const state = env.getState();
  prevHealth = [
    { ...state.fighters[0].health },
    { ...state.fighters[1].health }
  ];
}

function computeStepInfo(): Record<string, unknown> {
  const state = env.getState();
  const info: Record<string, unknown> = {};

  if (prevHealth) {
    const cur = state.fighters;
    info.damage_dealt_0 = Math.max(0, (prevHealth[0].headCurrent - cur[0].health.headCurrent)
      + (prevHealth[0].bodyCurrent - cur[0].health.bodyCurrent));
    info.damage_dealt_1 = Math.max(0, (prevHealth[1].headCurrent - cur[1].health.headCurrent)
      + (prevHealth[1].bodyCurrent - cur[1].health.bodyCurrent));
    info.head_damage_dealt_0 = Math.max(0, prevHealth[0].headCurrent - cur[0].health.headCurrent);
    info.head_damage_dealt_1 = Math.max(0, prevHealth[1].headCurrent - cur[1].health.headCurrent);
    info.body_damage_dealt_0 = Math.max(0, prevHealth[0].bodyCurrent - cur[0].health.bodyCurrent);
    info.body_damage_dealt_1 = Math.max(0, prevHealth[1].bodyCurrent - cur[1].health.bodyCurrent);

    // Counter-hit detection: damage dealt AND opponent was punching
    info.is_counter_0 = (info.damage_dealt_0 as number) > 0 && (
      cur[1].leftFist.active || cur[1].rightFist.active
    );
    info.is_counter_1 = (info.damage_dealt_1 as number) > 0 && (
      cur[0].leftFist.active || cur[0].rightFist.active
    );
  }

  return info;
}

function actionSpace() {
  return {
    type: 'discrete',
    n: 13,
    actions: ACTION_NAMES
  };
}

function handleRequest(request: ProtocolRequest) {
  switch (request.cmd) {
    case 'reset': {
      const observations = env.reset(request.seed ?? 1);
      if (request.record) {
        recording = [env.getState()];
        isRecording = true;
      }
      // Apply opponent health multiplier
      if (request.opponentHealthMult && request.opponentHealthMult !== 1) {
        env.setOpponentHealth(request.opponentHealthMult);
      }
      capturePrevHealth();
      return { ok: true, observations, state: env.getState(), actionSpace: actionSpace() };
    }
    case 'step': {
      if (env.getState().done && request.autoReset) {
        env.reset(request.seed ?? 1);
        if (isRecording) recording = [env.getState()];
        capturePrevHealth();
      }
      const actions: [number, number] = Array.isArray(request.actions) && request.actions.length === 2
        ? request.actions
        : [Action.Idle, Action.Idle];
      const result = env.step(actions);
      if (isRecording) recording.push(env.getState());
      const stepInfo = computeStepInfo();
      capturePrevHealth();
      return { ok: true, ...result, state: env.getState(), stepInfo };
    }
    case 'state':
      return { ok: true, state: env.getState(), observations: [env.getObservation(0), env.getObservation(1)] };
    case 'observation': {
      const fighter = request.fighter === 1 ? 1 : 0;
      return { ok: true, observation: env.getObservation(fighter) };
    }
    case 'get_recording':
      return { ok: true, recording, tickCount: recording.length };
    case 'close':
      return { ok: true, closing: true };
    default:
      return { ok: false, error: 'Unknown cmd. Use reset, step, state, observation, get_recording, or close.' };
  }
}

async function stdioServer() {
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout, terminal: false });
  console.log(JSON.stringify({ ok: true, service: 'rl-boxing-arena', protocol: 'jsonl', protocolVersion: 1, actionSpace: actionSpace() }));

  for await (const line of rl) {
    if (!line.trim()) continue;
    try {
      const request = JSON.parse(line) as ProtocolRequest;
      const response = handleRequest(request);
      console.log(JSON.stringify(response));
      if ('closing' in response) break;
    } catch (error) {
      console.log(JSON.stringify({ ok: false, error: error instanceof Error ? error.message : String(error) }));
    }
  }
}

function smokeTest() {
  console.log('[RL Simulator] Headless FightEnv smoke test started');
  const obs = env.reset(42);
  console.log(`[RL Simulator] Reset complete. Obs lengths: ${obs[0].length}, ${obs[1].length}`);

  for (let i = 0; i < 120; i++) {
    const result = env.step([Action.MoveForward, Action.MoveForward]);
    if (i % 20 === 0 || result.done) {
      console.log(
        `[RL Simulator] Tick ${result.info.tick} rewards=${result.rewards.map((v) => v.toFixed(3)).join(',')} done=${result.done}`
      );
    }
    if (result.done) break;
  }

  console.log('[RL Simulator] JSONL protocol example:');
  console.log('  pnpm rl:headless -- --stdio');
  console.log('  {"cmd":"reset","seed":42}');
  console.log('  {"cmd":"step","actions":[1,7]}');
  console.log('[RL Simulator] Smoke test complete');
}

if (process.argv.includes('--stdio')) {
  await stdioServer();
} else {
  smokeTest();
}
