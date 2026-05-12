<script lang="ts">
  import { Button } from '$lib/components/ui/button';
  import { Badge } from '$lib/components/ui/badge';
  import SettingsPopup from './SettingsPopup.svelte';

  let {
    paused,
    tick,
    alfaWins,
    betaWins,
    lastOutcome,
    speed,
    alfaMode,
    betaMode,
    checkpoint,
    alfaHp,
    betaHp,
    alfaStamina,
    betaStamina,
    onTogglePause,
    onStep,
    onReset,
    onSpeedChange,
    onAlfaModeChange,
    onBetaModeChange,
    onAlfaStyleChange,
    onBetaStyleChange,
    onCheckpointChange
  }: {
    paused: boolean;
    tick: number;
    alfaWins: number;
    betaWins: number;
    lastOutcome: string;
    speed: number;
    alfaMode: 'human' | 'scripted' | 'trained';
    betaMode: 'human' | 'scripted' | 'trained';
    checkpoint: string;
    alfaHp: string;
    betaHp: string;
    alfaStamina: number;
    betaStamina: number;
    onTogglePause: () => void;
    onStep: () => void;
    onReset: () => void;
    onSpeedChange: (s: number) => void;
    onAlfaModeChange: (m: 'human' | 'scripted' | 'trained') => void;
    onBetaModeChange: (m: 'human' | 'scripted' | 'trained') => void;
    onAlfaStyleChange: (s: 'brawler' | 'counter' | 'evasive' | 'sumo') => void;
    onBetaStyleChange: (s: 'brawler' | 'counter' | 'evasive' | 'sumo') => void;
    onCheckpointChange: (filename: string) => void;
  } = $props();

  let showSettings = $state(false);
</script>

<header class="glass-surface z-20 flex items-center gap-1.5 border-b border-border/50 px-2 py-1.5 sm:gap-3 sm:px-5 sm:py-2">
  <!-- left: scores + tick -->
  <div class="flex items-center gap-1.5 min-w-0 shrink-0 sm:gap-2">
    <h1 class="font-serif text-xs font-semibold whitespace-nowrap hidden sm:block sm:text-lg">RL Boxing Arena</h1>
    <Badge class="bg-indigo-500 text-white text-[10px] sm:text-xs py-0 px-1.5 sm:px-2">A {alfaWins}</Badge>
    <Badge class="bg-orange-500 text-white text-[10px] sm:text-xs py-0 px-1.5 sm:px-2">B {betaWins}</Badge>
    <Badge variant="secondary" class="text-[10px] sm:text-xs py-0 px-1.5 sm:px-2">Tick {tick}</Badge>
  </div>

  <!-- spacer -->
  <div class="flex-1 min-w-0"></div>

  <!-- center: HP stats (shown on md+ only) -->
  <div class="hidden md:flex items-center gap-2 text-xs">
    <span class="text-[11px] text-muted-foreground whitespace-nowrap" title="Head HP / Stamina">
      HP {alfaHp} · S {alfaStamina.toFixed(0)}
    </span>
    <span class="text-border">|</span>
    <span class="text-[11px] text-muted-foreground whitespace-nowrap" title="Head HP / Stamina">
      HP {betaHp} · S {betaStamina.toFixed(0)}
    </span>
  </div>

  <!-- spacer -->
  <div class="flex-1 min-w-0 hidden md:block"></div>

  <!-- right: action buttons -->
  <div class="flex items-center gap-1 sm:gap-2">
    <Button size="sm" variant="outline" onclick={onTogglePause} class="h-7 px-2 text-xs sm:h-8 sm:px-3" aria-label={paused ? 'Play' : 'Pause'}>
      {paused ? '▶ Play' : '⏸ Pause'}
    </Button>
    <Button size="sm" variant="outline" onclick={onStep} class="h-7 px-2 text-xs sm:h-8 sm:px-3">
      Step
    </Button>
    <Button size="sm" onclick={onReset} class="h-7 px-2 text-xs sm:h-8 sm:px-3">
      Reset
    </Button>

    <div class="relative">
      <Button size="sm" variant="ghost" onclick={() => showSettings = !showSettings} aria-label="Settings" class="h-7 w-7 p-0 sm:h-8 sm:w-8">
        ⚙
      </Button>
      {#if showSettings}
        <button
          class="fixed inset-0 z-30 cursor-default border-0 bg-transparent"
          onclick={() => showSettings = false}
          onkeydown={(e: KeyboardEvent) => e.key === 'Escape' && (showSettings = false)}
          aria-label="Close settings"
        ></button>
        <SettingsPopup
          {speed}
          {alfaMode}
          {betaMode}
          {checkpoint}
          onSpeedChange={(s) => { onSpeedChange(s); showSettings = false; }}
          onAlfaModeChange={(m) => { onAlfaModeChange(m); showSettings = false; }}
          onBetaModeChange={(m) => { onBetaModeChange(m); showSettings = false; }}
          onAlfaStyleChange={onAlfaStyleChange}
          onBetaStyleChange={onBetaStyleChange}
          onCheckpointChange={(f) => { onCheckpointChange(f); }}
          onClose={() => showSettings = false}
        />
      {/if}
    </div>
  </div>
</header>