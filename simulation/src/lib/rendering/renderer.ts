import { Engine, Scene, Color4, Vector3, DirectionalLight, Color3, FreeCamera } from '@babylonjs/core';
import { THEME } from './theme';
import { createCamera, fitCamera } from './camera';
import { createArena, createFighterMeshes } from './mesh-builder';
import { updateMeshes } from './mesh-updater';
import type { RenderState, FighterMeshes } from './types';
import type { FightState } from '$lib/types';

export function initRenderer(canvas: HTMLCanvasElement): RenderState {
  const engine = new Engine(canvas, true, { preserveDrawingBuffer: true, stencil: true });
  const scene = new Scene(engine);
  scene.clearColor = new Color4(...THEME.scene.bg, 1);

  const camera = createCamera(scene);
  fitCamera(camera, engine.getRenderWidth(), engine.getRenderHeight());

  const light = new DirectionalLight('light', new Vector3(0, -1, 0), scene);
  light.intensity = 1.0;
  light.diffuse = new Color3(1, 1, 1);
  light.specular = new Color3(0, 0, 0);

  createArena(scene);

  const meshByFighter = new Map<'alfa' | 'beta', FighterMeshes>();
  meshByFighter.set('alfa', createFighterMeshes('alfa', scene));
  meshByFighter.set('beta', createFighterMeshes('beta', scene));

  return { scene, engine, camera, meshByFighter };
}

export function renderFrame(state: RenderState, fightState: FightState) {
  updateMeshes(fightState.fighters, state.meshByFighter);
  state.scene.render();
}

export function resizeRenderer(state: RenderState, width: number, height: number) {
  state.engine.resize();
  fitCamera(state.camera, width, height);
}

export function disposeRenderer(state: RenderState) {
  state.engine.dispose();
}
