<script lang="ts">
  import { onMount } from 'svelte';
  import { initRenderer, renderFrame, resizeRenderer, disposeRenderer } from '$lib/rendering/renderer';
  import Play from '@lucide/svelte/icons/play';
  import Pause from '@lucide/svelte/icons/pause';
  import SkipBack from '@lucide/svelte/icons/skip-back';
  import SkipForward from '@lucide/svelte/icons/skip-forward';
  import type { FightState } from '$lib/types';
  import type { RenderState } from '$lib/rendering/types';

  type PlaybackSpeed = 0.5 | 1 | 2 | 4;

  let {
    recording,
    onTick,
  }: {
    recording: FightState[];
    onTick?: (tick: number, total: number) => void;
  } = $props();

  let canvasEl: HTMLCanvasElement = $state(null!);
  let renderState: RenderState | null = null;

  let playing = $state(true); // auto-play
  let speed: PlaybackSpeed = $state(1);
  let currentIndex = $state(0);
  let _mounted = false;

  const totalFrames = $derived(recording.length);

  let lastFrameTime = 0;
  let rafId = 0;

  export function togglePlay() {
    playing = !playing;
    if (playing) lastFrameTime = 0;
  }
  export function stepForward() { seekTo(Math.min(currentIndex + 1, totalFrames - 1)); }
  export function stepBackward() { seekTo(Math.max(currentIndex - 1, 0)); }
  export function seekTo(index: number) {
    playing = false;
    lastFrameTime = 0;
    currentIndex = Math.max(0, Math.min(index, totalFrames - 1));
    renderCurrentFrame();
    emitTick();
  }
  export function setSpeed(s: PlaybackSpeed) { speed = s; }

  onMount(() => {
    _mounted = true;
    renderState = initRenderer(canvasEl);

    const resizeObserver = new ResizeObserver(() => {
      if (renderState) resizeRenderer(renderState, canvasEl.clientWidth, canvasEl.clientHeight);
    });
    resizeObserver.observe(canvasEl);

    const RECORDING_FRAME_MS = 1000 / 60; // each recording frame = 1/60s

    function tick(now: number) {
      if (!_mounted) return;
      rafId = requestAnimationFrame(tick);

      if (!playing || currentIndex >= totalFrames - 1) return;

      if (lastFrameTime === 0) lastFrameTime = now;
      const elapsed = now - lastFrameTime;
      const interval = RECORDING_FRAME_MS / speed;

      if (elapsed >= interval) {
        const framesToAdvance = Math.min(
          Math.floor(elapsed / interval),
          totalFrames - 1 - currentIndex
        );
        currentIndex += framesToAdvance;
        lastFrameTime = now;

        if (currentIndex >= totalFrames - 1) {
          currentIndex = totalFrames - 1;
          playing = false;
        }
      }

      renderCurrentFrame();
      emitTick();
    }

    rafId = requestAnimationFrame(tick);

    renderCurrentFrame();

    return () => {
      _mounted = false;
      cancelAnimationFrame(rafId);
      resizeObserver.disconnect();
      if (renderState) disposeRenderer(renderState);
    };
  });

  function renderCurrentFrame() {
    if (renderState && recording[currentIndex]) {
      renderFrame(renderState, recording[currentIndex]);
    }
  }

  function emitTick() {
    if (_mounted) onTick?.(currentIndex, totalFrames);
  }
</script>

<div class="relative h-full w-full">
  <canvas bind:this={canvasEl} class="h-full w-full block"></canvas>

  <!-- Playback controls overlay -->
  <div class="absolute bottom-0 left-0 right-0 glass-surface border-t border-border/50 p-2 sm:p-3 flex flex-col gap-2">
    <!-- Seek bar -->
    <input
      type="range"
      min="0"
      max={totalFrames - 1}
      value={currentIndex}
      oninput={(e) => seekTo(Number(e.currentTarget.value))}
      class="w-full h-2 cursor-pointer accent-primary rounded-full appearance-none bg-muted [&::-webkit-slider-thumb]:appearance-auto [&::-webkit-slider-thumb]:size-4 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-primary"
    />

    <div class="flex items-center justify-between text-foreground text-sm">
      <div class="flex items-center gap-1 sm:gap-2">
        <button
          onclick={stepBackward}
          class="p-1 hover:bg-muted rounded transition-colors"
          title="Step back"
        >
          <SkipBack class="size-4" />
        </button>

        <button
          onclick={togglePlay}
          class="p-1 hover:bg-muted rounded transition-colors"
          title={playing ? 'Pause' : 'Play'}
        >
          {#if playing}
            <Pause class="size-5" />
          {:else}
            <Play class="size-5" />
          {/if}
        </button>

        <button
          onclick={stepForward}
          class="p-1 hover:bg-muted rounded transition-colors"
          title="Step forward"
        >
          <SkipForward class="size-4" />
        </button>

        <span class="ml-2 text-xs text-muted-foreground font-mono">
          {currentIndex + 1} / {totalFrames}
        </span>
      </div>

      <div class="flex items-center gap-0.5">
        {#each [0.5, 1, 2, 4] as s}
          <button
            onclick={() => setSpeed(s as PlaybackSpeed)}
            class="px-2 py-0.5 rounded text-xs transition-colors {speed === s ? 'bg-primary text-primary-foreground font-medium' : 'hover:bg-muted'}"
          >
            {s}&times;
          </button>
        {/each}
      </div>
    </div>
  </div>
</div>
