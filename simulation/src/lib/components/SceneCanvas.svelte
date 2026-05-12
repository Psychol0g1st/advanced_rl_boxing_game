<script lang="ts">
  import { onMount } from 'svelte';
  import { FightEnv, getFighterGeometry } from '$lib/arena/FightEnv';
  import { CONFIG } from '$lib/arena/Config';
  import { initRenderer, renderFrame, resizeRenderer, disposeRenderer } from '$lib/rendering/renderer';
  import { InputHandler } from '$lib/rendering/input';
  import type { GameUpdate, FightState } from '$lib/types';
  import { Action } from '$lib/types';
  import type { RenderState } from '$lib/rendering/types';

  type ControlMode = 'human' | 'scripted' | 'trained';
  type FighterStyle = 'brawler' | 'counter' | 'evasive' | 'sumo';
  type SpeedMultiplier = 1 | 2 | 4;

  let { onUpdate }: { onUpdate: (info: GameUpdate) => void } = $props();

  let canvasEl: HTMLCanvasElement = $state(null!);
  let renderState: RenderState | null = null;
  let env = new FightEnv(Date.now());
  let fightState: FightState = env.getState();
  let inputHandler: InputHandler | null = null;

  let _paused = $state(false);
  let _alfaMode: ControlMode = $state('human');
  let _betaMode: ControlMode = $state('scripted');
  let _alfaStyle: FighterStyle = $state('brawler');
  let _betaStyle: FighterStyle = $state('brawler');
  let _speed: SpeedMultiplier = $state(1);
  let _alfaWins = $state(0);
  let _betaWins = $state(0);
  let _lastOutcome = $state('Fight ready');
  let _lastScoredTick = -1;
  let _roundEndTimer = 0;
  let _mounted = false;

  // ── Trained AI state ─────────────────────────────────
  let _aiActions: [number, number] = [Action.Idle, Action.Idle];
  let _aiPending: [boolean, boolean] = [false, false];
  let _aiError = false;

  export function togglePause() { _paused = !_paused; emitUpdate(); }
  export function stepOnce() { doStep(); }
  export function resetFight() { doReset(); }
  export function setSpeed(v: number) { _speed = v as SpeedMultiplier; }
  export function setAlfaMode(m: string) { _alfaMode = m as ControlMode; }
  export function setBetaMode(m: string) { _betaMode = m as ControlMode; }
  export function setAlfaStyle(s: string) { _alfaStyle = s as FighterStyle; }
  export function setBetaStyle(s: string) { _betaStyle = s as FighterStyle; }

  function getFighterAction(index: 0 | 1): number {
    const mode = index === 0 ? _alfaMode : _betaMode;
    const style = index === 0 ? _alfaStyle : _betaStyle;
    if (mode === 'scripted') return env.scriptedAction(index, style);
    if (mode === 'trained') return _aiActions[index];
    return inputHandler!.actionFromKeys(index === 0 ? 'alfa' : 'beta');
  }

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
    if (_betaMode === 'trained') prefetchAiAction(1);
    if (_alfaMode === 'trained') prefetchAiAction(0);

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
          const alfaAction = getFighterAction(0);
          const betaAction = getFighterAction(1);
          const result = env.step([alfaAction, betaAction]);
          fightState = env.getState();
          if (result.done) {
            handleOutcome();
            _roundEndTimer = ROUND_END_DELAY;
          }
          accumulator -= CONFIG.dt;

          // Pre-fetch next AI action asynchronously
          if (_betaMode === 'trained' && !fightState.done) prefetchAiAction(1);
          if (_alfaMode === 'trained' && !fightState.done) prefetchAiAction(0);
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
    if (_betaMode === 'trained') prefetchAiAction(1);
    if (_alfaMode === 'trained') prefetchAiAction(0);
    emitUpdate();
  }

  function doStep() {
    if (fightState.done) return;
    const alfaAction = getFighterAction(0);
    const betaAction = getFighterAction(1);
    const result = env.step([alfaAction, betaAction]);
    fightState = env.getState();
    if (result.done) handleOutcome();
    if (_betaMode === 'trained' && !fightState.done) prefetchAiAction(1);
    if (_alfaMode === 'trained' && !fightState.done) prefetchAiAction(0);
    emitUpdate();
  }

  function handleOutcome() {
    if (!fightState.done || fightState.winner === undefined || fightState.tick === _lastScoredTick) return;
    _lastScoredTick = fightState.tick;
    if (fightState.winner === 0) _alfaWins += 1;
    if (fightState.winner === 1) _betaWins += 1;
    _lastOutcome = `${fightState.winner === 0 ? 'Alfa' : 'Beta'} wins by ${fightState.reason?.replace('_', ' ') ?? 'decision'}`;
  }

  function emitUpdate() {
    if (!_mounted) return;
    const [alfa, beta] = fightState.fighters;
    onUpdate({
      paused: _paused,
      tick: fightState.tick,
      alfaWins: _alfaWins,
      betaWins: _betaWins,
      lastOutcome: _lastOutcome,
      alfa: { ...alfa.health },
      beta: { ...beta.health }
    });
  }

  // ── Async AI action fetching ───────────────────────────
  async function prefetchAiAction(fighterIndex: 0 | 1) {
    if (_aiPending[fighterIndex]) return;
    _aiPending[fighterIndex] = true;
    try {
      const obs = env.getObservation(fighterIndex);
      const res = await fetch('/api/rl/predict', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ observation: obs }),
        signal: AbortSignal.timeout(1000),
      });
      if (res.ok) {
        const data = await res.json();
        _aiActions[fighterIndex] = data.action;
        _aiError = false;
      } else {
        _aiError = true;
      }
    } catch {
      _aiError = true;
      _aiActions[fighterIndex] = Action.Idle;
    } finally {
      _aiPending[fighterIndex] = false;
    }
  }
</script>

<canvas bind:this={canvasEl} class="h-full w-full block"></canvas>