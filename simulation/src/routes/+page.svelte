<script lang="ts">
  import SceneCanvas from '$lib/components/SceneCanvas.svelte';
  import GameHeader from '$lib/components/GameHeader.svelte';
  import type { GameUpdate } from '$lib/types';
  import Clapperboard from '@lucide/svelte/icons/clapperboard';
  import Eye from '@lucide/svelte/icons/eye';

  let canvas: any = $state(null);

  // UI state — kept in sync with canvas via onUpdate callback
  let paused = $state(false);
  let tick = $state(0);
  let alfaWins = $state(0);
  let betaWins = $state(0);
  let lastOutcome = $state('Fight ready');
  let alfaHp = $state('100/100');
  let betaHp = $state('100/100');
  let alfaStamina = $state(100);
  let betaStamina = $state(100);
  let speed = $state(1);
  let alfaMode = $state<'human' | 'scripted' | 'trained'>('human');
  let betaMode = $state<'human' | 'scripted' | 'trained'>('scripted');
  let alfaStyle = $state<'brawler' | 'counter' | 'evasive' | 'sumo'>('brawler');
  let betaStyle = $state<'brawler' | 'counter' | 'evasive' | 'sumo'>('brawler');
  let checkpoint = $state('');

  function handleUpdate(info: GameUpdate) {
    paused = info.paused;
    tick = info.tick;
    alfaWins = info.alfaWins;
    betaWins = info.betaWins;
    lastOutcome = info.lastOutcome;
    alfaHp = `${info.alfa.headCurrent.toFixed(0)} / ${info.alfa.headMax.toFixed(0)}`;
    betaHp = `${info.beta.headCurrent.toFixed(0)} / ${info.beta.headMax.toFixed(0)}`;
    alfaStamina = info.alfa.stamina;
    betaStamina = info.beta.stamina;
  }

  function togglePause() {
    canvas?.togglePause();
  }

  function doStep() {
    canvas?.stepOnce();
  }

  function doReset() {
    canvas?.resetFight();
    alfaWins = 0;
    betaWins = 0;
    lastOutcome = 'Fight reset';
  }

  function setSpeed(s: number) {
    speed = s;
    canvas?.setSpeed(s);
  }

  function setAlfaMode(m: 'human' | 'scripted' | 'trained') {
    alfaMode = m;
    canvas?.setAlfaMode(m);
  }

  function setBetaMode(m: 'human' | 'scripted' | 'trained') {
    betaMode = m;
    canvas?.setBetaMode(m);
  }

  function setAlfaStyle(s: 'brawler' | 'counter' | 'evasive' | 'sumo') {
    alfaStyle = s;
    canvas?.setAlfaStyle(s);
  }

  function setBetaStyle(s: 'brawler' | 'counter' | 'evasive' | 'sumo') {
    betaStyle = s;
    canvas?.setBetaStyle(s);
  }

  function setCheckpoint(filename: string) {
    checkpoint = filename;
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
    {alfaWins}
    {betaWins}
    {lastOutcome}
    {speed}
    {alfaMode}
    {betaMode}
    {checkpoint}
    {alfaHp}
    {betaHp}
    {alfaStamina}
    {betaStamina}
    onTogglePause={togglePause}
    onStep={doStep}
    onReset={doReset}
    onSpeedChange={setSpeed}
    onAlfaModeChange={setAlfaMode}
    onBetaModeChange={setBetaMode}
    onAlfaStyleChange={setAlfaStyle}
    onBetaStyleChange={setBetaStyle}
    onCheckpointChange={setCheckpoint}
  />

  <main class="relative flex-1 min-h-0">
    <SceneCanvas
      bind:this={canvas}
      onUpdate={handleUpdate}
    />

    <!-- Replay viewer link -->
    <a
      href="/replay"
      class="absolute top-3 right-30 flex items-center gap-1.5 px-3 py-1.5 glass-surface text-xs text-muted-foreground hover:text-foreground rounded-lg border border-border/50 hover:border-border transition-colors z-10"
    >
      <Clapperboard class="size-3.5" />
      <span class="hidden sm:inline">Replays</span>
    </a>

    <!-- Training viewer link -->
    <a
      href="/training"
      class="absolute top-3 right-3 flex items-center gap-1.5 px-3 py-1.5 glass-surface text-xs text-muted-foreground hover:text-foreground rounded-lg border border-border/50 hover:border-border transition-colors z-10"
    >
      <Eye class="size-3.5" />
      <span class="hidden sm:inline">Training</span>
    </a>
  </main>
</div>