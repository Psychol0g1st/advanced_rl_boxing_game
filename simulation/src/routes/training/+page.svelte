<script lang="ts">
  import TrainingCanvas from '$lib/components/TrainingCanvas.svelte';
  import { page } from '$app/state';

  // Read port(s) from URL params
  // Single: /training?port=8765
  // Multi:  /training?port=8765,8766,8767
  // Auto:   /training (no port → single panel on 8765)
  const params = $derived(() => {
    const portParam = page.url.searchParams.get('port');
    if (!portParam) return { mode: 'single' as const, ports: [8765] };
    const ports = portParam.split(',').map(Number).filter(p => p > 0 && p < 65536);
    if (ports.length === 0) return { mode: 'single' as const, ports: [8765] };
    if (ports.length === 1) return { mode: 'single' as const, ports };
    return { mode: 'multi' as const, ports };
  });

  const ports = $derived(params().ports);
  const isMulti = $derived(params().mode === 'multi');


</script>

<svelte:head>
  <title>Training Viewer — RL Boxing Arena</title>
</svelte:head>

<div class="flex flex-col h-full bg-gray-950">
  <!-- Header -->
  <div class="flex items-center justify-between px-4 py-2 border-b border-gray-800 bg-gray-900">
    <div class="flex items-center gap-3">
      <h1 class="text-sm font-semibold text-gray-100">Training Viewer</h1>
      <span class="text-[10px] px-1.5 py-0.5 rounded bg-indigo-900/50 text-indigo-300 border border-indigo-700/50">
        {isMulti ? `${ports.length} envs` : '1 env'}
      </span>
    </div>
    <div class="flex items-center gap-2 text-[10px] text-gray-500 font-mono">
      {#each ports as port, i}
        <span class="px-1.5 py-0.5 rounded bg-gray-800 text-gray-400">
          :{port}
        </span>
      {/each}
    </div>
  </div>

  <!-- Grid of training canvases -->
  <div class="flex-1 min-h-0 grid gap-1 p-1
    {isMulti && ports.length <= 2 ? 'grid-cols-2'
    : isMulti && ports.length <= 4 ? 'grid-cols-2'
    : isMulti && ports.length <= 9 ? 'grid-cols-3'
    : 'grid-cols-1'}">

    {#each ports as port, i}
      <div class="relative rounded-lg overflow-hidden border border-gray-800 bg-black">
        <TrainingCanvas
          wsPort={port}
          label={isMulti ? `Env ${i + 1}` : ''}
        />
      </div>
    {/each}
  </div>

  <!-- Footer hint -->
  <div class="px-4 py-1.5 border-t border-gray-800 bg-gray-900 text-[10px] text-gray-500">
    Run training with <code class="px-1 py-0.5 rounded bg-gray-800 text-indigo-300">--headed</code> to enable visualization.
    Multi-env: <code class="px-1 py-0.5 rounded bg-gray-800 text-indigo-300">/training?port=8765,8766,8767</code>
  </div>
</div>