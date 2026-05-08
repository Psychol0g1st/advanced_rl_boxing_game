export type Vec2 = { x: number; y: number };

export const V = {
  zero: (): Vec2 => ({ x: 0, y: 0 }),
  add: (a: Vec2, b: Vec2): Vec2 => ({ x: a.x + b.x, y: a.y + b.y }),
  sub: (a: Vec2, b: Vec2): Vec2 => ({ x: a.x - b.x, y: a.y - b.y }),
  mul: (a: Vec2, s: number): Vec2 => ({ x: a.x * s, y: a.y * s }),
  dot: (a: Vec2, b: Vec2): number => a.x * b.x + a.y * b.y,
  cross: (a: Vec2, b: Vec2): number => a.x * b.y - a.y * b.x,
  len2: (a: Vec2): number => a.x * a.x + a.y * a.y,
  len: (a: Vec2): number => Math.sqrt(a.x * a.x + a.y * a.y),
  dist: (a: Vec2, b: Vec2): number => V.len(V.sub(a, b)),
  normalize: (a: Vec2): Vec2 => {
    const l = V.len(a);
    return l < 1e-8 ? { x: 0, y: 0 } : { x: a.x / l, y: a.y / l };
  },
  clamp: (v: number, min: number, max: number): number => Math.max(min, Math.min(max, v)),
  clampMagnitude: (a: Vec2, max: number): Vec2 => {
    const l = V.len(a);
    if (l <= max || l === 0) return a;
    const s = max / l;
    return { x: a.x * s, y: a.y * s };
  },
  forward: (angle: number): Vec2 => ({ x: Math.cos(angle), y: Math.sin(angle) }),
  right: (angle: number): Vec2 => ({ x: -Math.sin(angle), y: Math.cos(angle) }),
  rotate: (a: Vec2, angle: number): Vec2 => ({
    x: a.x * Math.cos(angle) - a.y * Math.sin(angle),
    y: a.x * Math.sin(angle) + a.y * Math.cos(angle)
  }),
  project: (a: Vec2, b: Vec2): Vec2 => {
    const l2 = V.len2(b);
    if (l2 === 0) return V.zero();
    const s = V.dot(a, b) / l2;
    return V.mul(b, s);
  }
};

export function resolveCircleCollision(
  posA: Vec2,
  velA: Vec2,
  massA: number,
  radiusA: number,
  posB: Vec2,
  velB: Vec2,
  massB: number,
  radiusB: number,
  elasticity = 0.3
): { posA: Vec2; velA: Vec2; posB: Vec2; velB: Vec2 } {
  const d = V.sub(posB, posA);
  const dist = V.len(d);
  const minDist = radiusA + radiusB;

  if (dist >= minDist || dist < 1e-8) {
    return { posA, velA, posB, velB };
  }

  const normal = V.mul(d, 1 / dist);
  const overlap = minDist - dist;

  // Separate positions proportional to inverse mass (equal mass → 50/50)
  const totalMass = massA + massB;
  const ratioA = massB / totalMass;
  const ratioB = massA / totalMass;

  const newPosA = V.sub(posA, V.mul(normal, overlap * ratioA));
  const newPosB = V.add(posB, V.mul(normal, overlap * ratioB));

  // Elastic impulse along collision normal
  const relVel = V.sub(velB, velA);
  const velAlongNormal = V.dot(relVel, normal);

  if (velAlongNormal > 0) {
    return { posA: newPosA, velA, posB: newPosB, velB };
  }

  const impulse = -(1 + elasticity) * velAlongNormal / (1 / massA + 1 / massB);
  const impulseVec = V.mul(normal, impulse);

  return {
    posA: newPosA,
    velA: V.sub(velA, V.mul(impulseVec, 1 / massA)),
    posB: newPosB,
    velB: V.add(velB, V.mul(impulseVec, 1 / massB))
  };
}
