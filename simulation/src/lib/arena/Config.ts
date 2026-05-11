export const CONFIG = {
  dt: 1 / 60,
  maxEpisodeTicks: 60 * 60, // 60 seconds at 60 FPS

  // ── Arena ──────────────────────────────────────────
  ringRadius: 350,
  ringOutTicks: 15,

  // ── Fighter dimensions ─────────────────────────────
  bodyRadius: 55,
  headRadius: 32,
  fistRadius: 20,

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

  basePunchForce: 10,
  pushMultiplier: 0.8,
  torqueMultiplier: 0.01,

  punchStaminaCost: 8,

  // ── Guard / Blocking ──────────────────────────────
  guardFistProgress: 0.35,     // fist position when guarding (0=body, 1=full extend)
  guardDamageReduction: 0.60,  // 60% of damage absorbed by guard
  guardStaminaCost: 3,         // stamina cost per tick while guarding
  guardMoveSpeedMult: 0.50,    // half speed while guarding
  counterPunchBonus: 1.5,      // damage multiplier vs retracting arm
  clashKnockback: 0.15,        // knockback multiplier on arm clash (low)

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

  collisionElasticity: 0.05
} as const;
