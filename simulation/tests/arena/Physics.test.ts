import { describe, it, expect } from 'vitest';
import { V, resolveCircleCollision } from '../../src/lib/arena/Physics';

describe('Vec2 helpers', () => {
  it('zero returns origin', () => {
    expect(V.zero()).toEqual({ x: 0, y: 0 });
  });

  it('add', () => {
    expect(V.add({ x: 1, y: 2 }, { x: 3, y: 4 })).toEqual({ x: 4, y: 6 });
  });

  it('sub', () => {
    expect(V.sub({ x: 5, y: 3 }, { x: 2, y: 1 })).toEqual({ x: 3, y: 2 });
  });

  it('mul', () => {
    expect(V.mul({ x: 2, y: 3 }, 4)).toEqual({ x: 8, y: 12 });
  });

  it('dot', () => {
    expect(V.dot({ x: 1, y: 0 }, { x: 0, y: 1 })).toBe(0);
    expect(V.dot({ x: 2, y: 3 }, { x: 4, y: 5 })).toBe(23);
  });

  it('cross', () => {
    expect(V.cross({ x: 1, y: 0 }, { x: 0, y: 1 })).toBe(1);
    expect(V.cross({ x: 2, y: 3 }, { x: 4, y: 5 })).toBe(-2);
  });

  it('len2 and len', () => {
    const v = { x: 3, y: 4 };
    expect(V.len2(v)).toBe(25);
    expect(V.len(v)).toBe(5);
  });

  it('len of zero', () => {
    expect(V.len({ x: 0, y: 0 })).toBe(0);
  });

  it('dist', () => {
    expect(V.dist({ x: 0, y: 0 }, { x: 3, y: 4 })).toBe(5);
  });

  it('normalize', () => {
    const n = V.normalize({ x: 3, y: 4 });
    expect(n.x).toBeCloseTo(0.6);
    expect(n.y).toBeCloseTo(0.8);
    expect(V.len(n)).toBeCloseTo(1);
  });

  it('normalize zero-length', () => {
    expect(V.normalize({ x: 0, y: 0 })).toEqual({ x: 0, y: 0 });
  });

  it('clamp', () => {
    expect(V.clamp(5, 0, 10)).toBe(5);
    expect(V.clamp(-1, 0, 10)).toBe(0);
    expect(V.clamp(20, 0, 10)).toBe(10);
  });

  it('clampMagnitude', () => {
    const v = { x: 3, y: 4 };
    const c = V.clampMagnitude(v, 2.5);
    expect(V.len(c)).toBeCloseTo(2.5);
    expect(c.x).toBeCloseTo(1.5);
    expect(c.y).toBeCloseTo(2.0);
  });

  it('clampMagnitude under max does nothing', () => {
    const v = { x: 0.5, y: 0.5 };
    expect(V.clampMagnitude(v, 10)).toEqual(v);
  });

  it('forward', () => {
    const f = V.forward(0);
    expect(f.x).toBeCloseTo(1);
    expect(f.y).toBeCloseTo(0);
  });

  it('right', () => {
    const r = V.right(0);
    expect(r.x).toBeCloseTo(0);
    expect(r.y).toBeCloseTo(1);
  });

  it('rotate by PI/2', () => {
    const v = { x: 1, y: 0 };
    const r = V.rotate(v, Math.PI / 2);
    expect(r.x).toBeCloseTo(0);
    expect(r.y).toBeCloseTo(1);
  });

  it('project parallel', () => {
    const a = { x: 3, y: 4 };
    const b = { x: 0, y: 5 };
    const p = V.project(a, b);
    expect(p.x).toBeCloseTo(0);
    expect(p.y).toBeCloseTo(4);
  });
});

describe('resolveCircleCollision', () => {
  const zero = V.zero;

  it('no overlap returns original positions', () => {
    const res = resolveCircleCollision(
      { x: 0, y: 0 }, zero(), 1, 10,
      { x: 100, y: 0 }, zero(), 1, 10
    );
    expect(res.posA.x).toBe(0);
    expect(res.posB.x).toBe(100);
  });

  it('separates overlapping equal-mass circles', () => {
    // two radius-10 circles 10 units apart -> they overlap by 10
    const res = resolveCircleCollision(
      { x: 0, y: 0 }, zero(), 1, 10,
      { x: 10, y: 0 }, zero(), 1, 10
    );
    // centres should be pushed apart to exactly 20 (no overlap)
    const dist = V.len(V.sub(res.posB, res.posA));
    expect(dist).toBeCloseTo(20, 5);
  });

  it('transfers velocity on head-on collision', () => {
    const res = resolveCircleCollision(
      { x: 0, y: 0 }, { x: 5, y: 0 }, 1, 10,
      { x: 10, y: 0 }, { x: -3, y: 0 }, 1, 10
    );
    // approaching -> elasticity should reverse relative velocity
    expect(res.velA.x).toBeLessThan(0);
    expect(res.velB.x).toBeGreaterThan(0);
  });

  it('no separation when already separated', () => {
    const res = resolveCircleCollision(
      { x: 0, y: 0 }, { x: 0, y: 0 }, 1, 10,
      { x: 30, y: 0 }, { x: 0, y: 0 }, 1, 10
    );
    expect(res.posA.x).toBe(0);
    expect(res.posB.x).toBe(30);
  });
});
