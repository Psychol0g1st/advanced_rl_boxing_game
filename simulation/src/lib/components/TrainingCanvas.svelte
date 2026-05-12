<script lang="ts">
  import { onMount } from 'svelte';
  import { initRenderer, renderFrame, resizeRenderer, disposeRenderer } from '$lib/rendering/renderer';
  import type { FightState } from '$lib/types';
  import type { RenderState } from '$lib/rendering/types';

  let { wsPort = 8765, label = '' }: { wsPort?: number; label?: string } = $props();

  let canvasEl: HTMLCanvasElement = $state(null!);
  let renderState: RenderState | null = null;
  let connected = $state(false);
  let tick = $state(0);
  let fightState: FightState | null = $state(null);
  let ws: WebSocket | null = null;
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

  function connect() {
    if (ws) {
      ws.close();
      ws = null;
    }

    const url = `ws://localhost:${wsPort}`;
    ws = new WebSocket(url);

    ws.onopen = () => {
      connected = true;
      console.log(`[TrainingCanvas] Connected to ${url}`);
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'fightState') {
          fightState = data.state;
          tick = data.state.tick;
        }
      } catch (e) {
        // ignore parse errors
      }
    };

    ws.onclose = () => {
      connected = false;
      // Auto-reconnect after 2 seconds
      reconnectTimer = setTimeout(connect, 2000);
    };

    ws.onerror = () => {
      connected = false;
    };
  }

  onMount(() => {
    let disposed = false;

    renderState = initRenderer(canvasEl);

    const resizeObserver = new ResizeObserver(() => {
      if (renderState) resizeRenderer(renderState, canvasEl.clientWidth, canvasEl.clientHeight);
    });
    resizeObserver.observe(canvasEl);

    connect();

    renderState.engine.runRenderLoop(() => {
      if (disposed) return;
      if (renderState && fightState) {
        renderFrame(renderState, fightState);
      }
    });

    return () => {
      disposed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) ws.close();
      resizeObserver.disconnect();
      if (renderState) disposeRenderer(renderState);
    };
  });
</script>

<div class="relative w-full h-full">
  <!-- Status overlay -->
  <div class="absolute top-2 left-2 z-10 flex items-center gap-2 px-2 py-1 rounded text-xs
    {connected ? 'bg-green-900/60 text-green-300' : 'bg-red-900/60 text-red-300'}">
    <span class="inline-block w-1.5 h-1.5 rounded-full {connected ? 'bg-green-400 animate-pulse' : 'bg-red-400'}"></span>
    {connected ? 'Live' : 'Connecting...'}
  </div>

  {#if label}
    <div class="absolute top-2 right-2 z-10 px-2 py-1 rounded text-xs font-mono bg-black/40 text-gray-300">
      {label}
    </div>
  {/if}

  <!-- Health bars overlay -->
  {#if fightState}
    {@const alfa = fightState.fighters[0]}
    {@const beta = fightState.fighters[1]}
    <div class="absolute bottom-2 left-2 right-2 z-10 flex justify-between items-end px-1">
      <div class="flex flex-col gap-0.5 text-[10px]">
        <div class="text-indigo-400 font-mono">ALFA <span class="text-gray-400">t:{tick}</span></div>
        <div class="flex gap-1 items-center">
          <span class="text-gray-400 w-6">HP</span>
          <div class="w-24 h-2 bg-gray-700 rounded overflow-hidden">
            <div class="h-full bg-indigo-500 rounded transition-all duration-100"
                 style="width: {(alfa.health.headCurrent / alfa.health.headMax * 100).toFixed(0)}%"></div>
          </div>
          <span class="text-gray-400 w-14 text-right">{alfa.health.headCurrent.toFixed(0)}/{alfa.health.headMax.toFixed(0)}</span>
        </div>
        <div class="flex gap-1 items-center">
          <span class="text-gray-400 w-6">ST</span>
          <div class="w-24 h-2 bg-gray-700 rounded overflow-hidden">
            <div class="h-full bg-green-500 rounded transition-all duration-100"
                 style="width: {(alfa.health.stamina / alfa.health.staminaMax * 100).toFixed(0)}%"></div>
          </div>
        </div>
      </div>
      <div class="flex flex-col gap-0.5 text-[10px] items-end">
        <div class="text-orange-400 font-mono">BETA</div>
        <div class="flex gap-1 items-center">
          <span class="text-gray-400 w-14">{beta.health.headCurrent.toFixed(0)}/{beta.health.headMax.toFixed(0)}</span>
          <div class="w-24 h-2 bg-gray-700 rounded overflow-hidden">
            <div class="h-full bg-orange-500 rounded transition-all duration-100 float-right"
                 style="width: {(beta.health.headCurrent / beta.health.headMax * 100).toFixed(0)}%"></div>
          </div>
          <span class="text-gray-400 w-6">HP</span>
        </div>
        <div class="flex gap-1 items-center">
          <div class="w-24 h-2 bg-gray-700 rounded overflow-hidden">
            <div class="h-full bg-green-500 rounded transition-all duration-100 float-right"
                 style="width: {(beta.health.stamina / beta.health.staminaMax * 100).toFixed(0)}%"></div>
          </div>
          <span class="text-gray-400 w-6">ST</span>
        </div>
      </div>
    </div>
  {/if}

  <canvas bind:this={canvasEl} class="h-full w-full block"></canvas>
</div>