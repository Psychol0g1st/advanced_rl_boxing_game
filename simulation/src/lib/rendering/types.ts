import type { Fighter } from '$lib/types';

export type FighterMeshes = {
  bodyOutline: any;
  body: any;
  headOutline: any;
  head: any;
  leftArm: any;
  rightArm: any;
  leftFist: any;
  rightFist: any;
  direction: any;
  headBarBack: any;
  headBar: any;
  staminaBarBack: any;
  staminaBar: any;
};

export type RenderState = {
  scene: any;
  engine: any;
  camera: any;
  meshByFighter: Map<'blue' | 'red', FighterMeshes>;
};

export type RenderUpdate = {
  fighters: Fighter[];
};
