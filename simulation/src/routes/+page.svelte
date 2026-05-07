<script lang="ts">
  import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '$lib/components/ui/card';
  import SceneCanvas from '$lib/components/SceneCanvas.svelte';
</script>

<svelte:head>
  <title>RL Boxing Arena</title>
  <meta
    name="description"
    content="Top-down 2D boxing / sumo combat arena for reinforcement learning."
  />
</svelte:head>

<main class="mx-auto flex min-h-screen max-w-[1600px] flex-col gap-6 px-4 py-6 lg:px-6">
  <Card class="glass-surface rounded-[2rem]">
    <CardContent class="px-6 py-5">
      <div class="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div class="max-w-3xl">
          <p class="text-xs uppercase tracking-[0.35em] text-muted-foreground">RL Environment</p>
          <h1 class="mt-2 font-serif text-4xl leading-tight">Boxing Arena</h1>
          <p class="mt-3 text-base text-muted-foreground">
            A top-down 2D combat simulation where two circular fighters compete inside a ring.
            Built with SvelteKit, Babylon.js, and custom 2D physics.
          </p>
        </div>

        <div class="grid gap-3 sm:grid-cols-2">
          <Card class="bg-card/70">
            <CardHeader class="pb-2">
              <CardDescription>Fighters</CardDescription>
              <CardTitle class="text-3xl text-primary">2</CardTitle>
            </CardHeader>
          </Card>
          <Card class="bg-card/70">
            <CardHeader class="pb-2">
              <CardDescription>Physics</CardDescription>
              <CardTitle class="text-xl text-secondary">Custom 2D</CardTitle>
            </CardHeader>
          </Card>
        </div>
      </div>
    </CardContent>
  </Card>

  <section class="grid flex-1 gap-6">
    <SceneCanvas />
  </section>
</main>
