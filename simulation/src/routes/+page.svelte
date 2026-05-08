<script lang="ts">
  import SceneCanvas from '$lib/components/SceneCanvas.svelte';
  import GameHeader from '$lib/components/GameHeader.svelte';
  import type { GameUpdate } from '$lib/types';

  let canvas: any = $state(null);

  // UI state — kept in sync with canvas via onUpdate callback
  let paused = $state(false);
  let tick = $state(0);
  let blueWins = $state(0);
  let redWins = $state(0);
  let lastOutcome = $state('Fight ready');
  let blueHp = $state('100/100');
  let redHp = $state('100/100');
  let blueStamina = $state(100);
  let redStamina = $state(100);
  let speed = $state(1);
  let redMode = $state<'human' | 'scripted'>('human');

  function handleUpdate(info: GameUpdate) {
    paused = info.paused;
    tick = info.tick;
    blueWins = info.blueWins;
    redWins = info.redWins;
    lastOutcome = info.lastOutcome;
    blueHp = `${info.blue.headCurrent.toFixed(0)} / ${info.blue.headMax.toFixed(0)}`;
    redHp = `${info.red.headCurrent.toFixed(0)} / ${info.red.headMax.toFixed(0)}`;
    blueStamina = info.blue.stamina;
    redStamina = info.red.stamina;
  }

  function togglePause() {
    canvas?.togglePause();
  }

  function doStep() {
    canvas?.stepOnce();
  }

  function doReset() {
    canvas?.resetFight();
    blueWins = 0;
    redWins = 0;
    lastOutcome = 'Fight reset';
  }

  function setSpeed(s: number) {
    speed = s;
    canvas?.setSpeed(s);
  }

  function setRedMode(m: 'human' | 'scripted') {
    redMode = m;
    canvas?.setRedMode(m);
  }
</script>

<svelte:head>
  <title>RL Boxing Arena</title>
  <meta
    name="description"
    content="Top-down 2D boxing / sumo combat arena for reinforcement learning."
  />
</svelte:head>

<div class="flex h-full flex-col">
  <GameHeader
    {paused}
    {tick}
    {blueWins}
    {redWins}
    {lastOutcome}
    {speed}
    {redMode}
    {blueHp}
    {redHp}
    {blueStamina}
    {redStamina}
    onTogglePause={togglePause}
    onStep={doStep}
    onReset={doReset}
    onSpeedChange={setSpeed}
    onRedModeChange={setRedMode}
  />

  <main class="relative flex-1 min-h-0">
    <SceneCanvas
      bind:this={canvas}
      onUpdate={handleUpdate}
    />
  </main>
</div>
