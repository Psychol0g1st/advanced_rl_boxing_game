<script lang="ts">
  import { onMount } from 'svelte';
  import { Button } from '$lib/components/ui/button';
  import { Card, CardContent } from '$lib/components/ui/card';
  import Gamepad2 from '@lucide/svelte/icons/gamepad-2';
  import Bot from '@lucide/svelte/icons/bot';
  import Brain from '@lucide/svelte/icons/brain';
  import Loader from '@lucide/svelte/icons/loader';

  type ControlMode = 'human' | 'scripted' | 'trained';
  type FighterStyle = 'brawler' | 'counter' | 'evasive' | 'sumo';

  type CheckpointInfo = {
    filename: string;
    name: string;
    steps: number | null;
    size_bytes: number;
    is_final: boolean;
  };

  let {
    speed,
    alfaMode,
    betaMode,
    checkpoint,
    onSpeedChange,
    onAlfaModeChange,
    onBetaModeChange,
    onAlfaStyleChange,
    onBetaStyleChange,
    onCheckpointChange,
    onClose
  }: {
    speed: number;
    alfaMode: ControlMode;
    betaMode: ControlMode;
    checkpoint: string;
    onSpeedChange: (s: number) => void;
    onAlfaModeChange: (m: ControlMode) => void;
    onBetaModeChange: (m: ControlMode) => void;
    onAlfaStyleChange: (s: FighterStyle) => void;
    onBetaStyleChange: (s: FighterStyle) => void;
    onCheckpointChange: (filename: string) => void;
    onClose: () => void;
  } = $props();

  let alfaStyle = $state<FighterStyle>('brawler');
  let betaStyle = $state<FighterStyle>('brawler');
  let checkpoints: CheckpointInfo[] = $state([]);
  let currentCheckpoint: string | null = $state(null);
  let loadingCheckpoints = $state(false);
  let loadingModel = $state(false);
  let checkpointError: string | null = $state(null);
  let showCheckpointList = $state(false);

  const STYLES: { value: FighterStyle; label: string; desc: string }[] = [
    { value: 'brawler', label: 'Brawler', desc: 'Aggressive, always attacking' },
    { value: 'counter', label: 'Counter', desc: 'Defensive, waits to counter-punch' },
    { value: 'evasive', label: 'Evasive', desc: 'Stays at range, circles opponent' },
    { value: 'sumo', label: 'Sumo', desc: 'Pushes opponent to ring edge' },
  ];

  onMount(() => {
    if (alfaMode === 'trained' || betaMode === 'trained') fetchCheckpoints();
  });

  $effect(() => {
    if ((alfaMode === 'trained' || betaMode === 'trained') && checkpoints.length === 0) fetchCheckpoints();
  });

  async function fetchCheckpoints() {
    loadingCheckpoints = true;
    checkpointError = null;
    try {
      const res = await fetch('/api/rl/checkpoints', { signal: AbortSignal.timeout(3000) });
      if (res.ok) {
        const data = await res.json();
        checkpoints = data.checkpoints ?? [];
        currentCheckpoint = data.current ?? null;
      } else {
        const err = await res.json().catch(() => ({}));
        checkpointError = err.error || `Server error ${res.status}`;
      }
    } catch (err) {
      checkpointError = 'Inference server unreachable — start it with: uv run python -m inference_server';
    } finally {
      loadingCheckpoints = false;
    }
  }

  async function selectCheckpoint(filename: string) {
    loadingModel = true;
    checkpointError = null;
    try {
      const res = await fetch('/api/rl/load-checkpoint', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filename }),
        signal: AbortSignal.timeout(15000),
      });
      if (res.ok) {
        const data = await res.json();
        currentCheckpoint = data.checkpoint;
        onCheckpointChange(filename);
        showCheckpointList = false;
      } else {
        const err = await res.json().catch(() => ({}));
        checkpointError = err.detail || err.error || `Load failed (${res.status})`;
      }
    } catch (err) {
      checkpointError = 'Failed to load checkpoint — server unreachable';
    } finally {
      loadingModel = false;
    }
  }

  function formatSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function formatCheckpointLabel(cp: CheckpointInfo): string {
    if (cp.is_final) return `${cp.name} (final)`;
    if (cp.steps) return `${cp.name} (${cp.steps.toLocaleString()} steps)`;
    return cp.name;
  }

  function handleAlfaModeChange(m: ControlMode) {
    onAlfaModeChange(m);
  }

  function handleBetaModeChange(m: ControlMode) {
    onBetaModeChange(m);
  }
</script>

<Card class="absolute right-0 top-full mt-1 z-40 w-72 shadow-xl">
  <CardContent class="p-4 space-y-4">
    <div class="flex items-center justify-between">
      <h3 class="font-semibold text-sm">Settings</h3>
      <Button size="sm" variant="ghost" class="h-6 w-6 p-0" onclick={onClose}>✕</Button>
    </div>

    <!-- Speed selector -->
    <div>
      <p class="text-xs font-medium text-muted-foreground mb-2">Simulation Speed</p>
      <div class="flex gap-1">
        {#each [1, 2, 4] as s}
          <Button
            size="sm"
            variant={speed === s ? 'default' : 'outline'}
            class="flex-1"
            onclick={() => onSpeedChange(s)}
          >
            {s}×
          </Button>
        {/each}
      </div>
    </div>

    <!-- Alfa (A) fighter control -->
    <div>
      <p class="text-xs font-medium text-indigo-600 mb-1.5">Alfa (A) Fighter</p>
      <div class="flex gap-1 mb-2">
        <Button
          size="sm"
          variant={alfaMode === 'human' ? 'default' : 'outline'}
          class="flex-1 h-8 text-[11px]"
          title="Player 1 — WASD + QE keys"
          onclick={() => handleAlfaModeChange('human')}
        >
          <Gamepad2 class="size-3.5" />
        </Button>
        <Button
          size="sm"
          variant={alfaMode === 'scripted' ? 'default' : 'outline'}
          class="flex-1 h-8 text-[11px]"
          title="Scripted AI — heuristic opponent"
          onclick={() => handleAlfaModeChange('scripted')}
        >
          <Bot class="size-3.5" />
        </Button>
        <Button
          size="sm"
          variant={alfaMode === 'trained' ? 'default' : 'outline'}
          class="flex-1 h-8 text-[11px]"
          title="Trained AI — PPO neural network"
          onclick={() => handleAlfaModeChange('trained')}
        >
          <Brain class="size-3.5" />
        </Button>
      </div>
      {#if alfaMode === 'scripted'}
        <div class="flex gap-1">
          {#each STYLES as s}
            <Button
              size="sm"
              variant={alfaStyle === s.value ? 'default' : 'outline'}
              class="flex-1 h-6 text-[10px] px-1"
              title="{s.desc}"
              onclick={() => { alfaStyle = s.value; onAlfaStyleChange(s.value); }}
            >
              {s.label}
            </Button>
          {/each}
        </div>
      {/if}
    </div>

    <!-- Beta (B) fighter control -->
    <div>
      <p class="text-xs font-medium text-orange-500 mb-1.5">Beta (B) Fighter</p>
      <div class="flex gap-1 mb-2">
        <Button
          size="sm"
          variant={betaMode === 'human' ? 'default' : 'outline'}
          class="flex-1 h-8 text-[11px]"
          title="Player 2 — Arrow keys + NM"
          onclick={() => handleBetaModeChange('human')}
        >
          <Gamepad2 class="size-3.5" />
        </Button>
        <Button
          size="sm"
          variant={betaMode === 'scripted' ? 'default' : 'outline'}
          class="flex-1 h-8 text-[11px]"
          title="Scripted AI — heuristic opponent"
          onclick={() => handleBetaModeChange('scripted')}
        >
          <Bot class="size-3.5" />
        </Button>
        <Button
          size="sm"
          variant={betaMode === 'trained' ? 'default' : 'outline'}
          class="flex-1 h-8 text-[11px]"
          title="Trained AI — PPO neural network"
          onclick={() => handleBetaModeChange('trained')}
        >
          <Brain class="size-3.5" />
        </Button>
      </div>
      {#if betaMode === 'scripted'}
        <div class="flex gap-1">
          {#each STYLES as s}
            <Button
              size="sm"
              variant={betaStyle === s.value ? 'default' : 'outline'}
              class="flex-1 h-6 text-[10px] px-1"
              title="{s.desc}"
              onclick={() => { betaStyle = s.value; onBetaStyleChange(s.value); }}
            >
              {s.label}
            </Button>
          {/each}
        </div>
      {/if}
    </div>

    <!-- Checkpoint selector (visible only when either fighter is in trained mode) -->
    {#if alfaMode === 'trained' || betaMode === 'trained'}
      <div>
        <p class="text-xs font-medium text-muted-foreground mb-1.5">Checkpoint</p>

        {#if loadingCheckpoints}
          <div class="flex items-center gap-1.5 text-xs text-muted-foreground">
            <Loader class="size-3 animate-spin" />
            Loading checkpoints…
          </div>
        {:else if checkpointError && checkpoints.length === 0}
          <p class="text-[11px] text-destructive leading-snug">{checkpointError}</p>
        {:else if checkpoints.length > 0}
          <Button
            size="sm"
            variant="outline"
            class="w-full text-[11px] justify-start h-7 px-2"
            onclick={() => showCheckpointList = !showCheckpointList}
          >
            <Brain class="size-3 mr-1.5 shrink-0" />
            <span class="truncate">{currentCheckpoint ?? checkpoint ?? 'Select checkpoint…'}</span>
          </Button>

          {#if showCheckpointList}
            <div class="mt-1 border border-border rounded-md bg-background shadow-lg max-h-48 overflow-y-auto">
              {#each checkpoints as cp}
                <button
                  class="w-full text-left px-2 py-1.5 text-[11px] hover:bg-accent transition-colors flex items-center justify-between gap-1 {cp.filename === currentCheckpoint || cp.filename === checkpoint ? 'bg-accent/50 font-medium' : ''}"
                  onclick={() => selectCheckpoint(cp.filename)}
                  disabled={loadingModel}
                >
                  <span class="truncate">{formatCheckpointLabel(cp)}</span>
                  <span class="text-muted-foreground shrink-0">{formatSize(cp.size_bytes)}</span>
                </button>
              {/each}
            </div>
          {/if}

          {#if loadingModel}
            <div class="flex items-center gap-1.5 text-xs text-muted-foreground mt-1">
              <Loader class="size-3 animate-spin" />
              Loading model…
            </div>
          {/if}

          {#if checkpointError && checkpoints.length > 0}
            <p class="text-[11px] text-destructive leading-snug mt-1">{checkpointError}</p>
          {/if}
        {:else}
          <p class="text-[11px] text-muted-foreground">No checkpoints found</p>
        {/if}
      </div>
    {/if}

    <!-- Controls reference -->
    <div>
      <p class="text-xs font-medium text-muted-foreground mb-2">Keyboard Controls</p>
      <div class="grid grid-cols-2 gap-x-3 gap-y-1 text-[11px]">
        <div>
          <p class="font-semibold text-indigo-600">Alfa (A)</p>
          <p>W/S — Move fwd/back</p>
          <p>A/D — Turn left/right</p>
          <p>Z/C — Strafe left/right</p>
          <p>Q/E — Punch left/right</p>
        </div>
        <div>
          <p class="font-semibold text-orange-500">Beta (B)</p>
          <p>↑/↓ — Move fwd/back</p>
          <p>←/→ — Turn left/right</p>
          <p>,/. — Strafe left/right</p>
          <p>N/M — Punch left/right</p>
        </div>
      </div>
      <p class="mt-1 text-[11px] text-muted-foreground">Space — Pause/Resume</p>
    </div>
  </CardContent>
</Card>