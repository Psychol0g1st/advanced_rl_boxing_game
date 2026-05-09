<script lang="ts">
  import { onMount } from 'svelte';
  import { FightEnv, getFighterGeometry } from '$lib/arena/FightEnv';
  import { CONFIG } from '$lib/arena/Config';
  import { initRenderer, renderFrame, resizeRenderer, disposeRenderer } from '$lib/rendering/renderer';
  import { InputHandler } from '$lib/rendering/input';
  import type { GameUpdate, FightState } from '$lib/types';
  import { Action } from '$lib/types';
  import type { RenderState } from '$lib/rendering/types';

  type RedControlMode = 'human' | 'scripted' | 'trained';
  type SpeedMultiplier = 1 | 2 | 4;

  let { onUpdate }: { onUpdate: (info: GameUpdate) => void } = $props();

  let canvasEl: HTMLCanvasElement = $state(null!);
  let renderState: RenderState | null = null;
  let env = new FightEnv(Date.now());
  let fightState: FightState = env.getState();
  let inputHandler: InputHandler | null = null;

  let _paused = $state(false);
  let _redMode: RedControlMode = $state('human');
  let _speed: SpeedMultiplier = $state(1);
  let _blueWins = $state(0);
  let _redWins = $state(0);
  let _lastOutcome = $state('Fight ready');
  let _lastScoredTick = -1;
  let _roundEndTimer = 0;
  let _mounted = false;

  // ── Trained AI state ─────────────────────────────────
  let _aiAction: number = Action.Idle;
  let _aiPending = false;
  let _aiError = false;

  export function togglePause() { _paused = !_paused; emitUpdate(); }
  export function stepOnce() { doStep(); }
  export function resetFight() { doReset(); }
  export function setSpeed(v: number) { _speed = v as SpeedMultiplier; }
  export function setRedMode(m: string) { _redMode = m as RedControlMode; }

  onMount(() => {
    _mounted = true;
    let disposed = false;

    renderState = initRenderer(canvasEl);
    inputHandler = new InputHandler();

    const resizeObserver = new ResizeObserver(() => {
      if (renderState) resizeRenderer(renderState, canvasEl.clientWidth, canvasEl.clientHeight);
    });
    resizeObserver.observe(canvasEl);

    let accumulator = 0;
    let previousTime = performance.now();
    const ROUND_END_DELAY = 2.5;

    // Pre-fetch first AI action if in trained mode
    if (_redMode === 'trained') prefetchAiAction();

    renderState.engine.runRenderLoop(() => {
      const now = performance.now();
      const rawDt = Math.min(0.08, (now - previousTime) / 1000);
      previousTime = now;

      if (fightState.done) {
        _roundEndTimer -= rawDt;
        if (_roundEndTimer <= 0 && !_paused) {
          doReset();
        }
        accumulator = 0;
      } else if (!_paused) {
        accumulator = Math.min(accumulator + rawDt * _speed, 0.25);

        while (accumulator >= CONFIG.dt) {
          const blueAction = inputHandler!.actionFromKeys('blue');
          let redAction: number;
          if (_redMode === 'scripted') {
            redAction = env.scriptedAction(1);
          } else if (_redMode === 'trained') {
            redAction = _aiAction;
          } else {
            redAction = inputHandler!.actionFromKeys('red');
          }
          const result = env.step([blueAction, redAction]);
          fightState = env.getState();
          if (result.done) {
            handleOutcome();
            _roundEndTimer = ROUND_END_DELAY;
          }
          accumulator -= CONFIG.dt;

          // Pre-fetch next AI action asynchronously
          if (_redMode === 'trained' && !fightState.done) {
            prefetchAiAction();
          }
          if (fightState.done) break;
        }
        emitUpdate();
      } else {
        accumulator = 0;
      }

      if (renderState) renderFrame(renderState, fightState);
    });

    return () => {
      disposed = true;
      inputHandler?.dispose();
      resizeObserver.disconnect();
      if (renderState) disposeRenderer(renderState);
    };
  });

  function doReset() {
    env.reset(Date.now());
    fightState = env.getState();
    _paused = false;
    _lastScoredTick = -1;
    _lastOutcome = 'Fight reset';
    _roundEndTimer = 0;
    if (_redMode === 'trained') prefetchAiAction();
    emitUpdate();
  }

  function doStep() {
    if (fightState.done) return;
    const ba = inputHandler!.actionFromKeys('blue');
    let ra: number;
    if (_redMode === 'scripted') {
      ra = env.scriptedAction(1);
    } else if (_redMode === 'trained') {
      ra = _aiAction;
    } else {
      ra = inputHandler!.actionFromKeys('red');
    }
    const result = env.step([ba, ra]);
    fightState = env.getState();
    if (result.done) handleOutcome();
    if (_redMode === 'trained' && !fightState.done) prefetchAiAction();
    emitUpdate();
  }

  function handleOutcome() {
    if (!fightState.done || fightState.winner === undefined || fightState.tick === _lastScoredTick) return;
    _lastScoredTick = fightState.tick;
    if (fightState.winner === 0) _blueWins += 1;
    if (fightState.winner === 1) _redWins += 1;
    _lastOutcome = `${fightState.winner === 0 ? 'Blue' : 'Red'} wins by ${fightState.reason?.replace('_', ' ') ?? 'decision'}`;
  }

  function emitUpdate() {
    if (!_mounted) return;
    const [blue, red] = fightState.fighters;
    onUpdate({
      paused: _paused,
      tick: fightState.tick,
      blueWins: _blueWins,
      redWins: _redWins,
      lastOutcome: _lastOutcome,
      blue: { ...blue.health },
      red: { ...red.health }
    });
  }

  // ── Async AI action fetching ───────────────────────────
  async function prefetchAiAction() {
    if (_aiPending) return;
    _aiPending = true;
    try {
      const obs = env.getObservation(1); // opponent's (red's) perspective
      const res = await fetch('/api/rl/predict', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ observation: obs }),
        signal: AbortSignal.timeout(1000),
      });
      if (res.ok) {
        const data = await res.json();
        _aiAction = data.action;
        _aiError = false;
      } else {
        _aiError = true;
      }
    } catch {
      _aiError = true;
      _aiAction = Action.Idle;
    } finally {
      _aiPending = false;
    }
  }
</script>

<canvas bind:this={canvasEl} class="h-full w-full block"></canvas>
