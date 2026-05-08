<script lang="ts">
  import { Button } from '$lib/components/ui/button';
  import { Card, CardContent } from '$lib/components/ui/card';

  let {
    speed,
    redMode,
    onSpeedChange,
    onRedModeChange,
    onClose
  }: {
    speed: number;
    redMode: 'human' | 'scripted';
    onSpeedChange: (s: number) => void;
    onRedModeChange: (m: 'human' | 'scripted') => void;
    onClose: () => void;
  } = $props();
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

    <!-- Red control mode -->
    <div>
      <p class="text-xs font-medium text-muted-foreground mb-2">Red Fighter Control</p>
      <div class="flex gap-1">
        <Button
          size="sm"
          variant={redMode === 'human' ? 'default' : 'outline'}
          class="flex-1"
          onclick={() => onRedModeChange('human')}
        >
          2P Keyboard
        </Button>
        <Button
          size="sm"
          variant={redMode === 'scripted' ? 'default' : 'outline'}
          class="flex-1"
          onclick={() => onRedModeChange('scripted')}
        >
          Scripted
        </Button>
      </div>
    </div>

    <!-- Controls reference -->
    <div>
      <p class="text-xs font-medium text-muted-foreground mb-2">Keyboard Controls</p>
      <div class="grid grid-cols-2 gap-x-3 gap-y-1 text-[11px]">
        <div>
          <p class="font-semibold text-indigo-600">Blue</p>
          <p>W/S — Move fwd/back</p>
          <p>A/D — Turn left/right</p>
          <p>Z/C — Strafe left/right</p>
          <p>Q/E — Punch left/right</p>
        </div>
        <div>
          <p class="font-semibold text-rose-600">Red</p>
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
