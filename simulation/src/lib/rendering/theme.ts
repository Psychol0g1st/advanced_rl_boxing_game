import type { FistState } from '$lib/types';

export const THEME = {
  scene: { bg: [0.86, 0.84, 0.82] as const },

  arena: {
    borderWidth: 10,
    border: [0.38, 0.38, 0.40] as const,
    surface: [0.95, 0.94, 0.92] as const,
  },

  camera: { height: 900, minZ: 0.1, maxZ: 2000, margin: 200 },

  outline: { width: 4 },

  alfa: {
    body: [0.24, 0.40, 0.90] as const,
    head: [0.50, 0.60, 0.97] as const,
    arm: [0.20, 0.34, 0.78] as const,
    fist: [0.32, 0.50, 0.95] as const,
    outline: [0.10, 0.16, 0.40] as const,
    bar: [0.10, 0.50, 1.00] as const,
  },

  beta: {
    body: [0.92, 0.52, 0.14] as const,
    head: [0.97, 0.68, 0.36] as const,
    arm: [0.76, 0.40, 0.10] as const,
    fist: [0.90, 0.60, 0.24] as const,
    outline: [0.40, 0.20, 0.05] as const,
    bar: [1.00, 0.58, 0.10] as const,
  },

  arm: { thickness: 8, height: 0.14 },
  bar: { width: 84, height: 14, offset: 48, bg: [0.70, 0.70, 0.75] as const, bgAlpha: 0.8, stamina: [0.10, 1.00, 0.25] as const },

  fistAlpha: { idle: 0.55, extending: 1.0, retracting: 0.70, guarding: 0.85, cooldown: 0.40 } as Record<FistState, number>,
} as const;