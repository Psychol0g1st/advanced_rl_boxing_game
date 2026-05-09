import { CONFIG } from '$lib/arena/Config';
import { THEME } from './theme';
import type { FighterMeshes } from './types';
import { MeshBuilder, StandardMaterial, Color3 } from '@babylonjs/core';

export function createArena(scene: any) {
  const { borderWidth, border, surface } = THEME.arena;

  const ringBorder = MeshBuilder.CreateDisc(
    'ring-border',
    { radius: CONFIG.ringRadius + borderWidth / 2, tessellation: 128 },
    scene
  );
  ringBorder.rotation.x = Math.PI / 2;
  ringBorder.position.y = -0.01;
  ringBorder.material = makeMat('border-mat', border, scene);

  const ring = MeshBuilder.CreateDisc(
    'ring',
    { radius: CONFIG.ringRadius - borderWidth / 2, tessellation: 128 },
    scene
  );
  ring.rotation.x = Math.PI / 2;
  ring.material = makeMat('ring-mat', surface, scene);
}

export function createFighterMeshes(
  id: 'blue' | 'red',
  scene: any
): FighterMeshes {
  const palette = THEME[id];
  const outlineColor = palette.outline;

  const headBarBack = barMesh(`${id}-hbb`, THEME.bar.bg, THEME.bar.bgAlpha, scene);
  headBarBack.alphaIndex = 1; // Hátra kerül

  const headBar = barMesh(`${id}-hb`, palette.bar, 0.95, scene);
  headBar.alphaIndex = 2; // Előre kerül (mindig a háttér után rajzolódik ki)

  const staminaBarBack = barMesh(`${id}-sbb`, THEME.bar.bg, THEME.bar.bgAlpha, scene);
  staminaBarBack.alphaIndex = 1;

  const staminaBar = barMesh(`${id}-sb`, THEME.bar.stamina, 0.95, scene);
  staminaBar.alphaIndex = 2;

  return {
    bodyOutline: disc(`${id}-bodyO`, CONFIG.bodyRadius + THEME.outline.width, outlineColor, scene),
    body: disc(`${id}-body`, CONFIG.bodyRadius, palette.body, scene),
    headOutline: disc(`${id}-headO`, CONFIG.headRadius + THEME.outline.width, outlineColor, scene),
    head: disc(`${id}-head`, CONFIG.headRadius, palette.head, scene),
    leftArm: armMesh(`${id}-la`, palette.arm, scene),
    rightArm: armMesh(`${id}-ra`, palette.arm, scene),
    leftFist: disc(`${id}-lf`, CONFIG.fistRadius, palette.fist, scene),
    rightFist: disc(`${id}-rf`, CONFIG.fistRadius, palette.fist, scene),
    direction: directionMesh(`${id}-dir`, scene),
    headBarBack: headBarBack,
    headBar: headBar,
    staminaBarBack: staminaBarBack,
    staminaBar: staminaBar
  };
}

function disc(name: string, radius: number, rgb: readonly number[], scene: any) {
  const mesh = MeshBuilder.CreateDisc(name, { radius, tessellation: 48 }, scene);
  mesh.rotation.x = Math.PI / 2;
  mesh.material = makeMat(`${name}-mat`, rgb, scene);
  return mesh;
}

function armMesh(name: string, rgb: readonly number[], scene: any) {
  const { thickness, height } = THEME.arm;
  const mesh = MeshBuilder.CreateBox(name, { width: 1, height, depth: thickness }, scene);
  mesh.material = makeMat(`${name}-mat`, rgb, scene);
  return mesh;
}

function directionMesh(name: string, scene: any) {
  const { width, depth } = THEME.direction;
  const mesh = MeshBuilder.CreateBox(name, { width, height: 0.18, depth }, scene);
  mesh.material = makeMat(`${name}-mat`, THEME.direction.color, scene, THEME.direction.alpha);
  return mesh;
}

function barMesh(name: string, rgb: readonly number[], alpha: number, scene: any) {
  const { width, height } = THEME.bar;
  const mesh = MeshBuilder.CreateBox(name, { width, height: 0.15, depth: height }, scene);
  const mat = new StandardMaterial(`${name}-mat`, scene);
  mat.diffuseColor = new Color3(rgb[0], rgb[1], rgb[2]);
  mat.emissiveColor = new Color3(rgb[0], rgb[1], rgb[2]);
  mat.specularColor = new Color3(0, 0, 0);
  mat.alpha = alpha;
  mat.transparencyMode = 2; // MATERIAL_ALPHABLEND
  mat.disableLighting = true;
  mat.backFaceCulling = false;
  mesh.material = mat;
  return mesh;
}

function makeMat(name: string, rgb: readonly number[], scene: any, alpha = 1) {
  const mat = new StandardMaterial(name, scene);
  mat.diffuseColor = new Color3(rgb[0], rgb[1], rgb[2]);
  mat.emissiveColor = new Color3(rgb[0] * 0.3, rgb[1] * 0.3, rgb[2] * 0.3);
  mat.specularColor = new Color3(0, 0, 0);
  mat.alpha = alpha;
  mat.backFaceCulling = false;
  return mat;
}
