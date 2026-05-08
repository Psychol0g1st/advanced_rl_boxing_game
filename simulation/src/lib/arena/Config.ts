export const CONFIG = {
  dt: 1 / 60,
  maxEpisodeTicks: 60 * 60, // 60 seconds at 60 FPS

  // ── Arena ──────────────────────────────────────────
  ringRadius: 350,
  ringOutTicks: 15,

  // ── Fighter dimensions ─────────────────────────────
  bodyRadius: 55,
  headRadius: 32,
  fistRadius: 16,

  bodyMass: 1,

  headOffset: 44,
  fistBaseForward: 38,
  fistSideOffset: 34,
  punchLength: 76,

  moveAcceleration: 900,
  maxSpeed: 180,
  linearDamping: 0.92,

  angularAcceleration: 12,
  maxAngularSpeed: 5,
  angularDamping: 0.88,

  punchExtendTicks: 8,
  punchRetractTicks: 10,
  punchCooldownTicks: 6,

  punchExtendSpeed: 1 / 8,
  punchRetractSpeed: 1 / 10,

  basePunchForce: 28,
  pushMultiplier: 2.5,
  torqueMultiplier: 0.02,

  punchStaminaCost: 8,

  headMax: 100,
  bodyMax: 100,
  staminaMax: 100,

  headRecoveryRate: 4,
  bodyRecoveryRate: 2,
  staminaRecoveryRate: 12,

  headCurrentDamageMultiplier: 1.0,
  headMaxDamageMultiplier: 0.2,

  bodyDamageMultiplier: 0.7,
  staminaDamageMultiplier: 0.8,

  maxStunTicks: 60,

  collisionElasticity: 0.3
} as const;
