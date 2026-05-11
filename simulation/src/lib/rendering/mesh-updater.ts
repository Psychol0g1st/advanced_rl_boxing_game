import { THEME } from './theme';
import { CONFIG } from '$lib/arena/Config';
import { getFighterGeometry } from '$lib/arena/FightEnv';
import type { FighterMeshes } from './types';
import type { Fighter, Vec2 } from '$lib/types';

// Track blocked hit flash timers per fighter
const blockedFlash = new Map<string, number>();
const counterFlash = new Map<string, number>();

export function updateMeshes(fighters: Fighter[], meshByFighter: Map<'blue' | 'red', FighterMeshes>) {
  for (const fighter of fighters) {
    const meshes = meshByFighter.get(fighter.id);
    if (!meshes) continue;
    const geo = getFighterGeometry(fighter);

    placeDisc(meshes.bodyOutline, geo.body, 0.08);
    placeDisc(meshes.body, geo.body, 0.12);
    placeDisc(meshes.headOutline, geo.head, fighter.stunnedTicks > 0 ? 0.18 : 0.14);
    placeDisc(meshes.head, geo.head, fighter.stunnedTicks > 0 ? 0.20 : 0.16);

    placeArm(meshes.leftArm, geo.body, geo.leftFist, 0.10);
    placeArm(meshes.rightArm, geo.body, geo.rightFist, 0.10);

    placeDisc(meshes.leftFist, geo.leftFist, 0.22);
    placeDisc(meshes.rightFist, geo.rightFist, 0.22);
    setAlpha(meshes.leftFist, THEME.fistAlpha[fighter.leftFist.state]);
    setAlpha(meshes.rightFist, THEME.fistAlpha[fighter.rightFist.state]);

    // Blocked/counter visual feedback
    setFistColor(meshes.leftFist, fighter, fighter.leftFist);
    setFistColor(meshes.rightFist, fighter, fighter.rightFist);

    const fx = Math.cos(fighter.angle);
    const fy = Math.sin(fighter.angle);
    const dOff = THEME.direction.offset;
    meshes.direction.position.set(
      fighter.position.x + fx * dOff,
      0.19,
      fighter.position.y + fy * dOff
    );
    meshes.direction.rotation.y = -fighter.angle;

    updateBars(meshes, fighter);
  }
}

function updateBars(m: FighterMeshes, f: Fighter) {
  const bw = THEME.bar.width;
  const bh = THEME.bar.height;
  const hr = clamp01(f.health.headCurrent / f.health.headMax);
  const sr = clamp01(f.health.stamina / f.health.staminaMax);
  const bx = f.position.x - bw / 2;
  const bz = f.position.y - f.bodyRadius - THEME.bar.offset;

  placeBar(m.headBarBack, bx + bw / 2, bz, bw, 0.20);
  placeBar(m.staminaBarBack, bx + bw / 2, bz + bh + 3, bw, 0.20);
  placeBar(m.headBar, bx + (bw * hr) / 2, bz, Math.max(bw * hr, 1.0), 0.40);
  placeBar(m.staminaBar, bx + (bw * sr) / 2, bz + bh + 3, Math.max(bw * sr, 1.0), 0.40);
}

function placeDisc(m: any, p: Vec2, h: number) {
  m.position.set(p.x, h, p.y);
}

function placeArm(m: any, from: Vec2, to: Vec2, h: number) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const length = Math.sqrt(dx * dx + dy * dy);
  const angle = Math.atan2(dy, dx);
  m.position.set((from.x + to.x) / 2, h, (from.y + to.y) / 2);
  m.scaling.x = Math.max(0.001, length);
  m.rotation.y = -angle;
}

function placeBar(m: any, x: number, z: number, w: number, yOffset = 0.32) {
  m.position.set(x, yOffset, z);
  const scale = Math.max(0.02, w / THEME.bar.width);
  m.scaling.x = scale;
}

function setAlpha(m: any, a: number) {
  if (m.material) m.material.alpha = a;
}

function clamp01(v: number) {
  return Math.max(0, Math.min(1, v));
}

/** Change fist color to indicate blocked state or guard. */
function setFistColor(mesh: any, fighter: Fighter, fist: { state: string; blocked: boolean }) {
  if (!mesh.material) return;
  const palette = THEME[fighter.id];

  if (fist.blocked) {
    // Yellow flash for blocked/clashed punch
    mesh.material.diffuseColor = { r: 1.0, g: 0.9, b: 0.2 } as any;
    mesh.material.emissiveColor = { r: 1.0, g: 0.85, b: 0.1 } as any;
  } else if (fist.state === 'guarding') {
    // Brighter when guarding
    const c = palette.fist;
    mesh.material.diffuseColor = { r: Math.min(1, c[0] * 1.3), g: Math.min(1, c[1] * 1.3), b: Math.min(1, c[2] * 1.3) } as any;
    mesh.material.emissiveColor = { r: c[0] * 0.5, g: c[1] * 0.5, b: c[2] * 0.5 } as any;
  } else {
    // Normal
    mesh.material.diffuseColor = { r: palette.fist[0], g: palette.fist[1], b: palette.fist[2] } as any;
    mesh.material.emissiveColor = { r: palette.fist[0] * 0.3, g: palette.fist[1] * 0.3, b: palette.fist[2] * 0.3 } as any;
  }
}
