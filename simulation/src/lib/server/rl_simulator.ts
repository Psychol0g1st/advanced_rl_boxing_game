import readline from 'node:readline';
import { createServer } from 'node:http';
import { FightEnv } from '../arena/FightEnv.js';
import { ACTION_NAMES, Action, type FighterHealth, type FightState } from '../types.js';
import { WebSocket, WebSocketServer } from 'ws';

type ProtocolRequest = {
  cmd?: 'reset' | 'step' | 'state' | 'observation' | 'close' | 'get_recording';
  seed?: number;
  actions?: [number, number];
  fighter?: 0 | 1;
  autoReset?: boolean;
  record?: boolean;
  opponentHealthMult?: number;
};

// ── CLI arg parsing ──────────────────────────────────
const wsPortArg = process.argv.find(a => a.startsWith('--ws-port='));
const wsPort = wsPortArg ? parseInt(wsPortArg.split('=')[1], 10) : 0;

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
    n: 14,
    actions: ACTION_NAMES
  };
}

// ── WebSocket broadcast ─────────────────────────────
let wss: WebSocketServer | null = null;
let broadcastThrottleId: ReturnType<typeof setTimeout> | null = null;
let lastFightState: FightState | null = null;
const WS_BROADCAST_INTERVAL_MS = 33; // ~30 FPS cap

function broadcastState(state: FightState) {
  if (!wss) return;
  lastFightState = state;

  // Throttle: only schedule if not already pending
  if (broadcastThrottleId !== null) return;
  broadcastThrottleId = setTimeout(() => {
    broadcastThrottleId = null;
    if (!wss || !lastFightState) return;
    const data = JSON.stringify({ type: 'fightState', state: lastFightState });
    for (const client of wss.clients) {
      if (client.readyState === WebSocket.OPEN) {
        client.send(data);
      }
    }
  }, WS_BROADCAST_INTERVAL_MS);
}

function startWsServer(port: number) {
  const httpServer = createServer();
  wss = new WebSocketServer({ server: httpServer });

  wss.on('connection', (ws) => {
    // Send current state immediately on connect
    if (lastFightState) {
      ws.send(JSON.stringify({ type: 'fightState', state: lastFightState }));
    }
    ws.on('error', () => { /* ignore broken connections */ });
  });

  httpServer.on('error', (err: NodeJS.ErrnoException) => {
    if (err.code === 'EADDRINUSE') {
      process.stderr.write(`[WS] WARNING: Port ${port} already in use — visualization disabled for this env\n`);
      wss = null; // Disable broadcast for this env
    } else {
      process.stderr.write(`[WS] ERROR: ${err.message}\n`);
      wss = null;
    }
  });

  httpServer.listen(port, () => {
    // Log to stderr so it doesn't interfere with JSONL stdout
    process.stderr.write(`[WS] Training viewer WebSocket server on ws://localhost:${port}\n`);
  });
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
      const resetState = env.getState();
      broadcastState(resetState);
      return { ok: true, observations, state: resetState, actionSpace: actionSpace() };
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
      broadcastState(env.getState());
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
  // Start WebSocket server if requested (alongside stdio)
  if (wsPort > 0) {
    startWsServer(wsPort);
  }
  await stdioServer();
} else if (wsPort > 0) {
  // Standalone WS-only mode (no stdio) — for testing
  startWsServer(wsPort);
  process.stderr.write(`[WS] Standalone mode. Connect browser to ws://localhost:${wsPort}\n`);
  // Keep alive
  setInterval(() => { /* noop */ }, 600_000);
} else {
  smokeTest();
}