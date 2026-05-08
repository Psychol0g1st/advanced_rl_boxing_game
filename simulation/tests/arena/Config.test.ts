import { describe, it, expect } from 'vitest';
import { CONFIG } from '../../src/lib/arena/Config';

describe('CONFIG', () => {
  it('has positive dt', () => {
    expect(CONFIG.dt).toBeGreaterThan(0);
    expect(CONFIG.dt).toBeLessThan(0.1);
  });

  it('ring radius is reasonable', () => {
    expect(CONFIG.ringRadius).toBeGreaterThan(50);
    expect(CONFIG.ringRadius).toBeLessThan(5000);
  });

  it('fighter dimensions are positive', () => {
    expect(CONFIG.bodyRadius).toBeGreaterThan(0);
    expect(CONFIG.headRadius).toBeGreaterThan(0);
    expect(CONFIG.fistRadius).toBeGreaterThan(0);
  });

  it('head radius less than body radius', () => {
    expect(CONFIG.headRadius).toBeLessThan(CONFIG.bodyRadius);
  });

  it('movement values are positive', () => {
    expect(CONFIG.moveAcceleration).toBeGreaterThan(0);
    expect(CONFIG.maxSpeed).toBeGreaterThan(0);
  });

  it('damping is between 0 and 1', () => {
    expect(CONFIG.linearDamping).toBeGreaterThan(0);
    expect(CONFIG.linearDamping).toBeLessThan(1);
    expect(CONFIG.angularDamping).toBeGreaterThan(0);
    expect(CONFIG.angularDamping).toBeLessThan(1);
  });

  it('punch ticks are positive integers', () => {
    expect(Number.isInteger(CONFIG.punchExtendTicks)).toBe(true);
    expect(Number.isInteger(CONFIG.punchRetractTicks)).toBe(true);
    expect(Number.isInteger(CONFIG.punchCooldownTicks)).toBe(true);
    expect(CONFIG.punchExtendTicks).toBeGreaterThan(0);
    expect(CONFIG.punchRetractTicks).toBeGreaterThan(0);
  });

  it('collision elasticity between 0 and 1', () => {
    expect(CONFIG.collisionElasticity).toBeGreaterThanOrEqual(0);
    expect(CONFIG.collisionElasticity).toBeLessThanOrEqual(1);
  });

  it('stun ticks positive', () => {
    expect(CONFIG.maxStunTicks).toBeGreaterThan(0);
  });

  it('max episode ticks positive', () => {
    expect(CONFIG.maxEpisodeTicks).toBeGreaterThan(100);
  });
});
