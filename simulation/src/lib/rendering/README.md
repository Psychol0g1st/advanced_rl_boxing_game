# Rendering Module Architecture

## Overview

The Babylon.js rendering code has been refactored into small, modular, reusable components. Each file has a single responsibility and can be tested independently.

## File Structure

```
rendering/
├── index.ts           (7 lines)   - Barrel exports
├── types.ts           (28 lines)  - TypeScript interfaces
├── theme.ts           (39 lines)  - Visual constants (colors, sizes)
├── camera.ts          (30 lines)  - Camera creation & fitting
├── input.ts           (73 lines)  - Keyboard input handling
├── mesh-builder.ts    (124 lines) - Mesh factory functions
├── mesh-updater.ts    (80 lines)  - Per-frame mesh updates
├── renderer.ts        (43 lines)  - Babylon.js initialization
└── README.md                      - This file
```

**Total: 424 lines** (down from 562 in the monolithic SceneCanvas.svelte)

## Key Design Principles

### 1. Direct Imports (No Parameter Shadowing)

**Critical Fix:** Babylon.js constructors (`Color3`, `StandardMaterial`, etc.) are imported directly in each module rather than passed as parameters. This prevents runtime errors where parameter names shadow the actual constructors.

```typescript
// ✅ CORRECT - Direct import
import { Color3, StandardMaterial, MeshBuilder } from '@babylonjs/core';

function createMesh(scene: any) {
  const mat = new StandardMaterial('mat', scene);
  mat.diffuseColor = new Color3(1, 0, 0);
}

// ❌ WRONG - Parameter shadowing causes runtime errors
function createMesh(scene: any, StandardMaterial: any, Color3: any) {
  // Color3 is now a parameter, not the constructor!
}
```

### 2. Separation of Concerns

- **theme.ts**: All visual constants in one place (colors, sizes, alpha values)
- **camera.ts**: Camera setup and responsive fitting logic
- **mesh-builder.ts**: Factory functions for creating meshes (one-time setup)
- **mesh-updater.ts**: Per-frame mesh position/rotation updates
- **renderer.ts**: Babylon.js engine initialization and render loop
- **input.ts**: Keyboard input handling with Action mapping

### 3. Type Safety

All modules use TypeScript interfaces defined in `types.ts`:

```typescript
export type FighterMeshes = {
  bodyOutline: any;
  body: any;
  // ... etc
};

export type RenderState = {
  scene: any;
  engine: any;
  camera: any;
  meshByFighter: Map<'blue' | 'red', FighterMeshes>;
};
```

### 4. Reusability

Each module can be used independently:

```typescript
// Use just the mesh builder in a headless test
import { createFighterMeshes } from '$lib/rendering/mesh-builder';

// Use just the input handler in another component
import { InputHandler } from '$lib/rendering/input';

// Use the full renderer
import { initRenderer, renderFrame } from '$lib/rendering/renderer';
```

## Usage Example

```typescript
import { onMount } from 'svelte';
import { initRenderer, renderFrame, disposeRenderer } from '$lib/rendering/renderer';
import { InputHandler } from '$lib/rendering/input';
import type { RenderState } from '$lib/rendering/types';

let canvas: HTMLCanvasElement;
let renderState: RenderState;
let input: InputHandler;

onMount(() => {
  renderState = initRenderer(canvas);
  input = new InputHandler();
  
  renderState.engine.runRenderLoop(() => {
    // Update game state...
    renderFrame(renderState, fightState);
  });
  
  return () => {
    input.dispose();
    disposeRenderer(renderState);
  };
});
```

## Testing

TypeScript checks run with:
```bash
pnpm check
```

Full build:
```bash
pnpm build
```

## Lessons Learned

### The Parameter Shadowing Trap

TypeScript's structural type system doesn't catch runtime errors where function parameters shadow imported constructors. The code:

```typescript
function makeMat(name: string, StandardMaterial: any, Color3: any) {
  return new StandardMaterial(name, scene); // Runtime error!
}
```

Passes TypeScript checks because `StandardMaterial: any` is a valid parameter. But at runtime, `StandardMaterial` is `undefined` (or the wrong value).

**Solution:** Import Babylon.js modules directly in each file. Never pass constructors as parameters.

### Why TypeScript Didn't Catch This

TypeScript checks:
- Type compatibility ✓
- Function signatures ✓
- Import/export paths ✓

TypeScript doesn't check:
- Runtime parameter shadowing of imports ✗
- Whether `any` parameters will receive the correct constructors ✗

**Fix:** Use direct imports and let the compiler resolve the actual constructors.
