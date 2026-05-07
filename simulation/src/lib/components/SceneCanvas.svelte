<script lang="ts">
  import { onMount } from 'svelte';
  import { Card } from '$lib/components/ui/card';

  let canvasElement: HTMLCanvasElement;
  let engine: import('@babylonjs/core').Engine | null = null;

  onMount(() => {
    void initBabylon();

    return () => {
      engine?.dispose();
    };
  });

  async function initBabylon() {
    const { Engine, Scene, Color4, OrthographicCamera, Vector3, HemisphericLight, MeshBuilder, StandardMaterial, Color3 } =
      await import('@babylonjs/core');

    engine = new Engine(canvasElement, true, {
      preserveDrawingBuffer: true,
      stencil: true
    });

    const scene = new Scene(engine);
    scene.clearColor = new Color4(0.96, 0.95, 0.92, 1);

    // Top-down orthographic camera
    const camera = new OrthographicCamera(
      'camera',
      -300,
      300,
      300,
      -300,
      0.1,
      1000,
      Vector3.Up(),
      scene
    );
    camera.position = new Vector3(0, 500, 0);
    camera.target = Vector3.Zero();

    const light = new HemisphericLight('light', new Vector3(0, 1, 0), scene);
    light.intensity = 1.0;

    // Ring placeholder
    const ring = MeshBuilder.CreateDisc('ring', { radius: 500, tessellation: 64 }, scene);
    ring.rotation.x = Math.PI / 2;
    const ringMaterial = new StandardMaterial('ring-mat', scene);
    ringMaterial.diffuseColor = new Color3(0.98, 0.97, 0.94);
    ring.material = ringMaterial;

    // Ring outline (thin torus)
    const ringEdge = MeshBuilder.CreateTorus('ring-edge', { diameter: 1000, thickness: 3, tessellation: 64 }, scene);
    ringEdge.rotation.x = Math.PI / 2;
    const edgeMaterial = new StandardMaterial('edge-mat', scene);
    edgeMaterial.diffuseColor = new Color3(0.3, 0.3, 0.3);
    edgeMaterial.emissiveColor = new Color3(0.1, 0.1, 0.1);
    ringEdge.material = edgeMaterial;

    // Fighter placeholders
    const blueBody = MeshBuilder.CreateDisc('blue-body', { radius: 32, tessellation: 32 }, scene);
    blueBody.rotation.x = Math.PI / 2;
    blueBody.position = new Vector3(-120, 0.1, 0);
    const blueMat = new StandardMaterial('blue-mat', scene);
    blueMat.diffuseColor = new Color3(0.39, 0.4, 0.95);
    blueBody.material = blueMat;

    const redBody = MeshBuilder.CreateDisc('red-body', { radius: 32, tessellation: 32 }, scene);
    redBody.rotation.x = Math.PI / 2;
    redBody.position = new Vector3(120, 0.1, 0);
    const redMat = new StandardMaterial('red-mat', scene);
    redMat.diffuseColor = new Color3(0.96, 0.25, 0.37);
    redBody.material = redMat;

    engine.runRenderLoop(() => {
      scene.render();
    });

    window.addEventListener('resize', () => {
      engine?.resize();
    });
  }
</script>

<Card class="glass-surface relative overflow-hidden rounded-[2rem]">
  <div class="pointer-events-none absolute inset-x-0 top-0 z-10 flex items-center justify-between bg-gradient-to-b from-card/90 to-transparent px-6 py-5">
    <div>
      <p class="text-xs uppercase tracking-[0.3em] text-muted-foreground">Babylon.js 2D</p>
      <h2 class="font-serif text-2xl font-semibold">Arena Renderer</h2>
    </div>
  </div>

  <canvas bind:this={canvasElement} class="h-full min-h-[560px] w-full rounded-[2rem]"></canvas>
</Card>
