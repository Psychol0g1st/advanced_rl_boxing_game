<script lang="ts">
  import ReplayCanvas from '$lib/components/ReplayCanvas.svelte';
  import { Button } from '$lib/components/ui/button';
  import { Badge } from '$lib/components/ui/badge';
  import Upload from '@lucide/svelte/icons/upload';
  import ArrowLeft from '@lucide/svelte/icons/arrow-left';
  import Film from '@lucide/svelte/icons/film';
  import LoaderCircle from '@lucide/svelte/icons/loader-circle';
  import type { FightState } from '$lib/types';

  type RecordingMeta = { name: string; label: string };

  let recordings: RecordingMeta[] = $state([]);
  let selectedRecording: string | null = $state(null);
  let frames: FightState[] = $state([]);
  let loading = $state(false);
  let error = $state('');
  let currentTick = $state(0);
  let totalTicks = $state(0);

  async function loadList() {
    try {
      const res = await fetch('/api/recordings');
      const data = await res.json();
      recordings = data.recordings || [];
    } catch {
      recordings = [];
    }
  }

  async function loadRecording(name: string) {
    loading = true;
    error = '';
    try {
      const res = await fetch(`/api/recordings?file=${encodeURIComponent(name)}`);
      const data = await res.json();
      if (data.error) {
        error = data.error;
        return;
      }
      selectedRecording = name;
      frames = data.frames || [];
      totalTicks = frames.length;
      currentTick = 0;
    } catch (e) {
      error = 'Failed to load recording';
    } finally {
      loading = false;
    }
  }

  function handleFileUpload(e: Event) {
    const input = e.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;

    loading = true;
    error = '';
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const data = JSON.parse(reader.result as string);
        selectedRecording = file.name;
        frames = data.frames || [];
        totalTicks = frames.length;
        currentTick = 0;
      } catch {
        error = 'Invalid JSON file';
      }
      loading = false;
    };
    reader.onerror = () => {
      error = 'Failed to read file';
      loading = false;
    };
    reader.readAsText(file);
  }

  $effect(() => {
    loadList();
  });
</script>

<svelte:head>
  <title>Replay Viewer — RL Boxing Arena</title>
</svelte:head>

<div class="flex h-full flex-col">
  {#if !selectedRecording}
    <!-- Empty state -->
    <div class="flex h-full flex-col">
      <header class="glass-surface z-20 flex items-center gap-1.5 border-b border-border/50 px-2 py-1.5 sm:gap-3 sm:px-5 sm:py-2">
        <a href="/" class="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors">
          <ArrowLeft class="size-4" />
          <span class="hidden sm:inline">Back to Arena</span>
        </a>
        <div class="flex-1"></div>
        <h1 class="font-serif text-xs font-semibold whitespace-nowrap sm:text-lg">Replay Viewer</h1>
        <div class="flex-1"></div>
        <div class="w-[68px] sm:w-[84px]"></div> <!-- balance the back link -->
      </header>

      <main class="flex flex-col items-center justify-center flex-1 gap-6 p-8">
        <Film class="size-12 text-muted-foreground/40" />

        <div class="text-center">
          <h2 class="text-xl font-semibold text-foreground">No recording loaded</h2>
          <p class="mt-1 text-sm text-muted-foreground">Upload a recording file or pick one from the list below</p>
        </div>

        <!-- Upload button -->
        <label
          class="inline-flex items-center gap-2 px-5 py-2.5 bg-primary hover:bg-primary/90 text-primary-foreground rounded-lg cursor-pointer text-sm font-medium transition-colors shadow-sm"
        >
          <Upload class="size-4" />
          Upload Recording File
          <input type="file" accept=".json" onchange={handleFileUpload} class="hidden" />
        </label>

        <!-- Available recordings -->
        {#if recordings.length > 0}
          <div class="w-full max-w-md">
            <p class="text-xs text-muted-foreground mb-3 text-center">— or choose from available —</p>
            <div class="grid gap-1.5 max-h-64 overflow-y-auto pr-1">
              {#each recordings as rec}
                <button
                  onclick={() => loadRecording(rec.name)}
                  class="text-left px-4 py-2.5 bg-card hover:bg-muted rounded-lg transition-colors border border-border hover:border-primary/50"
                >
                  <span class="text-sm font-medium">{rec.label}</span>
                  <span class="block text-xs text-muted-foreground">{rec.name}</span>
                </button>
              {/each}
            </div>
          </div>
        {:else}
          <p class="text-xs text-muted-foreground">
            No recordings found in <code class="bg-muted px-1 py-0.5 rounded text-[11px]">rl_agent/recordings/</code>.
            Run <code class="bg-muted px-1 py-0.5 rounded text-[11px]">uv run python scripts/train_basic.py --record-demos</code> to generate some.
          </p>
        {/if}

        {#if error}
          <Badge variant="destructive" class="text-xs">{error}</Badge>
        {/if}
      </main>
    </div>

  {:else if loading}
    <main class="flex items-center justify-center flex-1 gap-3 text-muted-foreground">
      <LoaderCircle class="size-5 animate-spin" />
      <span class="text-sm">Loading recording...</span>
    </main>

  {:else if frames.length === 0}
    <main class="flex items-center justify-center flex-1">
      <Badge variant="destructive">Recording contains no frames</Badge>
    </main>

  {:else}
    <!-- Header bar -->
    <header class="glass-surface z-20 flex items-center gap-1.5 border-b border-border/50 px-2 py-1.5 sm:gap-3 sm:px-5 sm:py-2">
      <a href="/" class="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors">
        <ArrowLeft class="size-4" />
        <span class="hidden sm:inline">Back to Arena</span>
      </a>

      <div class="flex-1 min-w-0"></div>

      <div class="flex items-center gap-2 min-w-0">
        <Badge variant="secondary" class="text-[10px] sm:text-xs py-0 px-1.5 sm:px-2 truncate max-w-[200px]">
          {selectedRecording}
        </Badge>
        <Badge class="bg-muted-foreground/20 text-muted-foreground text-[10px] sm:text-xs py-0 px-1.5 sm:px-2">
          {totalTicks} frames
        </Badge>
      </div>

      <div class="flex-1 min-w-0"></div>

      <label
        class="inline-flex items-center gap-1 px-2 py-1 text-xs text-muted-foreground hover:text-foreground hover:bg-muted rounded transition-colors cursor-pointer"
      >
        <Upload class="size-3.5" />
        <span class="hidden sm:inline">Load</span>
        <input type="file" accept=".json" onchange={handleFileUpload} class="hidden" />
      </label>

      <Button size="sm" variant="ghost" class="h-7 px-2 text-xs sm:h-8 sm:px-3"
        onclick={() => { selectedRecording = null; frames = []; }}>
        <Film class="size-3.5 sm:mr-1" />
        <span class="hidden sm:inline">Browse</span>
      </Button>
    </header>

    <!-- Replay canvas -->
    <main class="flex-1 min-h-0">
      <ReplayCanvas
        recording={frames}
        onTick={(tick, total) => { currentTick = tick; totalTicks = total; }}
      />
    </main>
  {/if}
</div>
