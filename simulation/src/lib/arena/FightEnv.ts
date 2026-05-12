import { CONFIG } from './Config.js';
import { V, resolveCircleCollision, type Vec2 } from './Physics.js';
import { Action, type Fighter, type FightState, type Fist, type Observation, type StepResult } from '../types.js';

export type FighterIndex = 0 | 1;

type StepInternals = {
  damage: [number, number];
  headHits: [number, number];
  bodyHits: [number, number];
  blocked: [number, number];     // number of blocks per fighter
  countered: [number, number];   // number of counter-punches per fighter
};

class SeededRandom {
  #state: number;

  constructor(seed = 1) {
    this.#state = seed >>> 0 || 1;
  }

  next(): number {
    this.#state = (1664525 * this.#state + 1013904223) >>> 0;
    return this.#state / 0x100000000;
  }

  range(min: number, max: number): number {
    return min + (max - min) * this.next();
  }
}

export class FightEnv {
  #rng = new SeededRandom(1);
  #state: FightState;

  constructor(seed = 1) {
    this.#state = this.#createInitialState(seed);
  }

  reset(seed = 1): [Observation, Observation] {
    this.#state = this.#createInitialState(seed);
    return [this.getObservation(0), this.getObservation(1)];
  }

  setOpponentHealth(mult: number): void {
    const opp = this.#state.fighters[1];
    opp.health.headMax = CONFIG.headMax * mult;
    opp.health.headCurrent = opp.health.headMax;
    opp.health.bodyMax = CONFIG.bodyMax * mult;
    opp.health.bodyCurrent = opp.health.bodyMax;
  }

  step(actions: [Action | number, Action | number]): StepResult {
    if (this.#state.done) {
      const emptyInternals: StepInternals = {
        damage: [0, 0], headHits: [0, 0], bodyHits: [0, 0],
        blocked: [0, 0], countered: [0, 0]
      };
      return this.#result([0, 0], emptyInternals);
    }

    const internals: StepInternals = {
      damage: [0, 0],
      headHits: [0, 0],
      bodyHits: [0, 0],
      blocked: [0, 0],
      countered: [0, 0]
    };

    this.#applyAction(this.#state.fighters[0], this.#coerceAction(actions[0]));
    this.#applyAction(this.#state.fighters[1], this.#coerceAction(actions[1]));

    for (const fighter of this.#state.fighters) {
      this.#advanceFighter(fighter);
      this.#advanceFist(fighter.leftFist);
      this.#advanceFist(fighter.rightFist);
    }

    this.#resolveBodyCollision();
    this.#resolveFistClashes(internals);
    this.#resolvePunches(internals);
    this.#checkTerminal();
    this.#state.tick += 1;

    if (!this.#state.done && this.#state.tick >= this.#state.maxTicks) {
      const score0 = this.#scoreForTimeout(this.#state.fighters[0]);
      const score1 = this.#scoreForTimeout(this.#state.fighters[1]);
      this.#state.done = true;
      this.#state.winner = score0 >= score1 ? 0 : 1;
      this.#state.reason = 'timeout';
    }

    return this.#result(this.#rewards(internals), internals);
  }

  getState(): FightState {
    return JSON.parse(JSON.stringify(this.#state)) as FightState;
  }

  getObservation(index: FighterIndex): Observation {
    const self = this.#state.fighters[index];
    const opponent = this.#state.fighters[index === 0 ? 1 : 0];
    const forward = V.forward(self.angle);
    const right = V.right(self.angle);
    const rel = V.sub(opponent.position, self.position);
    const relVel = V.sub(opponent.velocity, self.velocity);
    const dist = V.len(rel);
    const angleToOpponent = Math.atan2(V.cross(forward, rel), V.dot(forward, rel));
    const relativeFacing = normalizeAngle(opponent.angle - self.angle);
    const ringDistance = CONFIG.ringRadius - (V.len(self.position) + self.bodyRadius);

    // Guard state: 1 if either fist is guarding
    const selfGuarding = (self.leftFist.state === 'guarding' || self.rightFist.state === 'guarding') ? 1 : 0;
    const oppGuarding = (opponent.leftFist.state === 'guarding' || opponent.rightFist.state === 'guarding') ? 1 : 0;

    const obs = [
      V.dot(self.velocity, forward) / CONFIG.maxSpeed,
      V.dot(self.velocity, right) / CONFIG.maxSpeed,
      self.angularVelocity / CONFIG.maxAngularSpeed,
      V.dot(rel, forward) / CONFIG.ringRadius,
      V.dot(rel, right) / CONFIG.ringRadius,
      dist / (CONFIG.ringRadius * 2),
      Math.sin(angleToOpponent),
      Math.cos(angleToOpponent),
      Math.sin(relativeFacing),
      Math.cos(relativeFacing),
      V.dot(relVel, forward) / CONFIG.maxSpeed,
      V.dot(relVel, right) / CONFIG.maxSpeed,
      self.health.headCurrent / self.health.headMax,
      self.health.bodyCurrent / self.health.bodyMax,
      self.health.stamina / self.health.staminaMax,
      opponent.health.headCurrent / opponent.health.headMax,
      opponent.health.bodyCurrent / opponent.health.bodyMax,
      opponent.health.stamina / opponent.health.staminaMax,
      self.leftFist.progress,
      fistStateValue(self.leftFist),
      self.leftFist.active ? 1 : 0,
      self.rightFist.progress,
      fistStateValue(self.rightFist),
      self.rightFist.active ? 1 : 0,
      opponent.leftFist.progress,
      fistStateValue(opponent.leftFist),
      opponent.leftFist.active ? 1 : 0,
      opponent.rightFist.progress,
      fistStateValue(opponent.rightFist),
      opponent.rightFist.active ? 1 : 0,
      ringDistance / CONFIG.ringRadius,
      self.stunnedTicks / CONFIG.maxStunTicks,
      opponent.stunnedTicks / CONFIG.maxStunTicks,
      this.#state.tick / this.#state.maxTicks,
      this.#state.done ? 1 : 0,
      selfGuarding,
      oppGuarding
    ];

    return obs.map((value) => Number.isFinite(value) ? V.clamp(value, -1, 1) : 0);
  }

  getFighterGeometry(fighter: Fighter) {
    return getFighterGeometry(fighter);
  }

  scriptedAction(index: FighterIndex, style: 'brawler' | 'counter' | 'evasive' | 'sumo' = 'brawler'): Action {
    const self = this.#state.fighters[index];
    const opponent = this.#state.fighters[index === 0 ? 1 : 0];
    const rel = V.sub(opponent.position, self.position);
    const forward = V.forward(self.angle);
    const distance = V.len(rel);
    const signedAngle = Math.atan2(V.cross(forward, rel), V.dot(forward, rel));
    const ringSafety = (CONFIG.ringRadius - V.len(self.position)) / CONFIG.ringRadius;
    const oppPunching = opponent.leftFist.state === 'extending' || opponent.rightFist.state === 'extending';

    // ── Style: Brawler — aggressive, always closing distance and punching
    if (style === 'brawler') {
      if (self.stunnedTicks > 0) return Action.Idle;
      if (Math.abs(signedAngle) > 0.20) return signedAngle > 0 ? Action.TurnLeft : Action.TurnRight;
      if (ringSafety < 0.15) return Action.MoveForward;
      if (oppPunching && distance < 130 && this.#rng.next() < 0.25) return Action.Block;
      if (distance > 110) return Action.MoveForward;
      if (distance < 55) {
        const r = this.#rng.next();
        if (r < 0.3) return Action.MoveBackward;
        return Action.PunchLeft;
      }
      const r = this.#rng.next();
      if (r < 0.55) return this.#rng.next() < 0.5 ? Action.PunchLeft : Action.PunchRight;
      if (r < 0.70) return Action.MoveForward;
      if (r < 0.85) return this.#rng.next() < 0.5 ? Action.MoveLeft : Action.MoveRight;
      return Action.Block;
    }

    // ── Style: Counter — defensive, waits for opponent to punch, then counters
    if (style === 'counter') {
      if (self.stunnedTicks > 0) return Action.Idle;
      if (Math.abs(signedAngle) > 0.3) return signedAngle > 0 ? Action.TurnLeft : Action.TurnRight;
      if (ringSafety < 0.15) return Action.MoveForward;
      if (oppPunching && distance < 130) return Action.Block;
      if (distance > 140) return Action.MoveForward;
      if (distance < 60) {
        const r = this.#rng.next();
        if (r < 0.5) return Action.MoveBackward;
        if (r < 0.8) return Action.MoveLeft;
        return Action.MoveRight;
      }
      const r = this.#rng.next();
      if (r < 0.20) return this.#rng.next() < 0.5 ? Action.PunchLeft : Action.PunchRight;
      if (r < 0.55) return this.#rng.next() < 0.5 ? Action.MoveLeft : Action.MoveRight;
      if (r < 0.75) return Action.Block;
      if (r < 0.90) return Action.MoveBackward;
      return Action.MoveForward;
    }

    // ── Style: Evasive — stays at range, circles, picks shots carefully
    if (style === 'evasive') {
      if (self.stunnedTicks > 0) return Action.Idle;
      if (Math.abs(signedAngle) > 0.35) return signedAngle > 0 ? Action.TurnLeft : Action.TurnRight;
      if (ringSafety < 0.25) return Action.MoveForward;
      if (distance < 70) {
        const r = this.#rng.next();
        if (r < 0.4) return Action.MoveBackward;
        if (r < 0.7) return this.#rng.next() < 0.5 ? Action.MoveLeft : Action.MoveRight;
        return Action.Block;
      }
      if (distance < 110) {
        const r = this.#rng.next();
        if (r < 0.15) return this.#rng.next() < 0.5 ? Action.PunchLeft : Action.PunchRight;
        if (r < 0.70) return this.#rng.next() < 0.5 ? Action.MoveForwardTurnLeft : Action.MoveForwardTurnRight;
        return Action.MoveBackward;
      }
      // Far away: close distance cautiously
      const r = this.#rng.next();
      if (r < 0.50) return this.#rng.next() < 0.5 ? Action.MoveForwardTurnLeft : Action.MoveForwardTurnRight;
      return Action.MoveForward;
    }

    // ── Style: Sumo — pushes to ring edge, focuses on body blows and pushing
    if (style === 'sumo') {
      if (self.stunnedTicks > 0) return Action.Idle;
      if (Math.abs(signedAngle) > 0.20) return signedAngle > 0 ? Action.TurnLeft : Action.TurnRight;
      // Push toward center when near edge
      if (ringSafety < 0.30) return Action.MoveForward;

      // Check if opponent is near edge — rush them
      const oppRingSafety = (CONFIG.ringRadius - V.len(opponent.position)) / CONFIG.ringRadius;
      if (oppRingSafety < 0.30 && distance < 160) return Action.MoveForward;

      if (distance > 120) return Action.MoveForward;
      if (distance < 60) {
        const r = this.#rng.next();
        if (r < 0.45) return Action.MoveForward; // push
        if (r < 0.70) return this.#rng.next() < 0.5 ? Action.PunchLeft : Action.PunchRight;
        return Action.Block;
      }
      const r = this.#rng.next();
      if (r < 0.40) return Action.MoveForward;
      if (r < 0.65) return this.#rng.next() < 0.5 ? Action.PunchLeft : Action.PunchRight;
      if (r < 0.80) return Action.Block;
      return this.#rng.next() < 0.5 ? Action.MoveLeft : Action.MoveRight;
    }

    // Fallback (should never reach, but satisfies type checker)
    return Action.Idle;
  }

  #createInitialState(seed: number): FightState {
    this.#rng = new SeededRandom(seed);
    const ringR = CONFIG.ringRadius;

    // Random spawn: pick random positions inside the ring (70% of radius
    // to avoid starting too close to the edge). Ensure fighters don't overlap.
    const spawnFighter = (label: 'alfa' | 'beta', otherPos: Vec2 | null): { pos: Vec2; angle: number } => {
      for (let attempt = 0; attempt < 50; attempt++) {
        const angle = this.#rng.range(0, Math.PI * 2);
        const dist = this.#rng.range(0, ringR * 0.7);
        const pos = { x: Math.cos(angle) * dist, y: Math.sin(angle) * dist };
        // Ensure not overlapping with the other fighter (min 2× bodyRadius apart)
        if (otherPos === null || V.len(V.sub(pos, otherPos)) > CONFIG.bodyRadius * 3) {
          // Face a random direction
          const facing = this.#rng.range(-Math.PI, Math.PI);
          return { pos, angle: facing };
        }
      }
      // Fallback: opposite sides
      return { pos: { x: 0, y: 0 }, angle: 0 };
    };

    const alfa = spawnFighter('alfa', null);
    const beta = spawnFighter('beta', alfa.pos);

    return {
      fighters: [
        createFighter('alfa', alfa.pos, alfa.angle),
        createFighter('beta', beta.pos, beta.angle)
      ],
      tick: 0,
      maxTicks: CONFIG.maxEpisodeTicks,
      done: false
    };
  }

  #coerceAction(action: Action | number): Action {
    return Number.isInteger(action) && action >= Action.Idle && action <= Action.Block
      ? action as Action
      : Action.Idle;
  }

  #applyAction(fighter: Fighter, action: Action): void {
    if (fighter.stunnedTicks > 0) return;

    const forward = V.forward(fighter.angle);
    const right = V.right(fighter.angle);
    let acceleration = V.zero();
    let turn = 0;

    // Check if fighter is guarding
    const isGuarding = fighter.leftFist.state === 'guarding' || fighter.rightFist.state === 'guarding';
    const speedMult = isGuarding ? CONFIG.guardMoveSpeedMult : 1.0;

    switch (action) {
      case Action.Block:
        this.#tryGuard(fighter);
        break;
      case Action.MoveForward:
        acceleration = V.add(acceleration, forward);
        break;
      case Action.MoveBackward:
        acceleration = V.sub(acceleration, forward);
        break;
      case Action.MoveLeft:
        acceleration = V.sub(acceleration, right);
        break;
      case Action.MoveRight:
        acceleration = V.add(acceleration, right);
        break;
      case Action.TurnLeft:
        turn = 1;
        break;
      case Action.TurnRight:
        turn = -1;
        break;
      case Action.PunchLeft:
        this.#tryPunch(fighter, fighter.leftFist);
        break;
      case Action.PunchRight:
        this.#tryPunch(fighter, fighter.rightFist);
        break;
      case Action.MoveForwardTurnLeft:
        acceleration = V.add(acceleration, forward);
        turn = 1;
        break;
      case Action.MoveForwardTurnRight:
        acceleration = V.add(acceleration, forward);
        turn = -1;
        break;
      case Action.MoveBackwardTurnLeft:
        acceleration = V.sub(acceleration, forward);
        turn = 1;
        break;
      case Action.MoveBackwardTurnRight:
        acceleration = V.sub(acceleration, forward);
        turn = -1;
        break;
    }

    // If not blocking this tick, release guard
    if (action !== Action.Block && isGuarding) {
      this.#releaseGuard(fighter);
    }

    if (V.len2(acceleration) > 0) {
      fighter.velocity = V.add(
        fighter.velocity,
        V.mul(V.normalize(acceleration), CONFIG.moveAcceleration * CONFIG.dt * speedMult)
      );
      fighter.velocity = V.clampMagnitude(fighter.velocity, CONFIG.maxSpeed * speedMult);
    }

    if (turn !== 0) {
      fighter.angularVelocity += turn * CONFIG.angularAcceleration * CONFIG.dt;
      fighter.angularVelocity = V.clamp(fighter.angularVelocity, -CONFIG.maxAngularSpeed, CONFIG.maxAngularSpeed);
    }
  }

  #tryGuard(fighter: Fighter): void {
    // Put both fists into guarding position if they're idle/cooldown
    for (const fist of [fighter.leftFist, fighter.rightFist]) {
      if (fist.state === 'idle' || fist.state === 'cooldown') {
        fist.state = 'guarding';
        fist.progress = CONFIG.guardFistProgress;
        fist.active = true;
        fist.hasHit = false;
        fist.blocked = false;
        fist.cooldownTicks = 0;
      }
      // If fist is extending/retracting, it continues — can't guard mid-punch
    }

    // Guard costs stamina per tick
    fighter.health.stamina = Math.max(
      0,
      fighter.health.stamina - CONFIG.guardStaminaCost * CONFIG.dt
    );
  }

  #releaseGuard(fighter: Fighter): void {
    for (const fist of [fighter.leftFist, fighter.rightFist]) {
      if (fist.state === 'guarding') {
        fist.state = 'idle';
        fist.progress = 0;
        fist.active = false;
        fist.blocked = false;
      }
    }
  }

  #tryPunch(fighter: Fighter, fist: Fist): void {
    if (fist.state !== 'idle' && fist.state !== 'guarding') return;
    if (fighter.health.stamina < CONFIG.punchStaminaCost) return;

    // Release guard on other fist when punching
    const otherFist = fist.side === 'left' ? fighter.rightFist : fighter.leftFist;
    if (otherFist.state === 'guarding') {
      // Keep the other fist guarding if we want, or release it
      // We'll keep the other guard up for defensive punching
    }

    fighter.health.stamina = Math.max(0, fighter.health.stamina - CONFIG.punchStaminaCost);
    fist.state = 'extending';
    fist.progress = 0;
    fist.velocity = CONFIG.punchExtendSpeed;
    fist.active = true;
    fist.cooldownTicks = 0;
    fist.hasHit = false;
    fist.blocked = false;
  }

  #advanceFighter(fighter: Fighter): void {
    if (fighter.stunnedTicks > 0) fighter.stunnedTicks -= 1;
    if (fighter.cooldownTicks > 0) fighter.cooldownTicks -= 1;

    fighter.position = V.add(fighter.position, V.mul(fighter.velocity, CONFIG.dt));
    fighter.angle = normalizeAngle(fighter.angle + fighter.angularVelocity * CONFIG.dt);

    fighter.velocity = V.mul(fighter.velocity, CONFIG.linearDamping);
    fighter.angularVelocity *= CONFIG.angularDamping;

    fighter.health.stamina = V.clamp(
      fighter.health.stamina + CONFIG.staminaRecoveryRate * CONFIG.dt,
      0,
      fighter.health.staminaMax
    );
  }

  #advanceFist(fist: Fist): void {
    if (fist.state === 'idle') {
      fist.progress = 0;
      fist.active = false;
      fist.hasHit = false;
      fist.blocked = false;
      return;
    }

    if (fist.state === 'guarding') {
      // Guarding fist stays at guardFistProgress, active = true
      fist.progress = CONFIG.guardFistProgress;
      fist.active = true;
      fist.hasHit = false;
      fist.blocked = false;
      return;
    }

    if (fist.state === 'extending') {
      fist.progress += CONFIG.punchExtendSpeed;
      fist.active = true;
      if (fist.progress >= 1) {
        fist.progress = 1;
        fist.state = 'retracting';
        fist.velocity = -CONFIG.punchRetractSpeed;
      }
      return;
    }

    if (fist.state === 'retracting') {
      fist.progress -= CONFIG.punchRetractSpeed;
      fist.active = fist.progress > 0.12;
      if (fist.progress <= 0) {
        fist.progress = 0;
        fist.state = 'cooldown';
        fist.active = false;
        fist.cooldownTicks = CONFIG.punchCooldownTicks;
      }
      return;
    }

    if (fist.state === 'cooldown') {
      fist.cooldownTicks -= 1;
      fist.active = false;
      if (fist.cooldownTicks <= 0) {
        fist.cooldownTicks = 0;
        fist.state = 'idle';
        fist.hasHit = false;
        fist.blocked = false;
      }
    }
  }

  #resolveBodyCollision(): void {
    const [a, b] = this.#state.fighters;
    const resolved = resolveCircleCollision(
      a.position,
      a.velocity,
      a.bodyMass,
      a.bodyRadius,
      b.position,
      b.velocity,
      b.bodyMass,
      b.bodyRadius,
      CONFIG.collisionElasticity
    );

    a.position = resolved.posA;
    a.velocity = resolved.velA;
    b.position = resolved.posB;
    b.velocity = resolved.velB;
  }

  // ── Fist-vs-Fist Clash Resolution ───────────────────────────

  #resolveFistClashes(internals: StepInternals): void {
    const [a, b] = this.#state.fighters;
    const dist = V.len(V.sub(b.position, a.position));

    // Both fighters must be in punch range for any arm interaction
    // Max punch reach from body center = fistBaseForward + punchLength
    const maxReach = CONFIG.fistBaseForward + CONFIG.punchLength;
    const maxClashDist = CONFIG.bodyRadius * 2 + maxReach * 2;
    if (dist > maxClashDist) return;

    // Check same-side pairs: both left, or both right
    // "Same side" means same arena-side, which is opposite fist sides
    // (blue-left faces red-right when they face each other)
    const pairings: { af: Fist; bf: Fist; sameSide: boolean }[] = [
      { af: a.leftFist, bf: b.rightFist, sameSide: true },   // both on same arena-side
      { af: a.rightFist, bf: b.leftFist, sameSide: true },  // both on same arena-side
      { af: a.leftFist, bf: b.leftFist, sameSide: false },   // opposite sides
      { af: a.rightFist, bf: b.rightFist, sameSide: false }, // opposite sides
    ];

    for (const { af, bf, sameSide } of pairings) {
      // Only same-side pairings can clash (arms that actually cross paths)
      if (!sameSide) continue;

      // ── Both extending: arm clash → both blocked ──
      if (af.state === 'extending' && bf.state === 'extending' && !af.hasHit && !bf.hasHit) {
        af.hasHit = true;
        bf.hasHit = true;
        af.blocked = true;
        bf.blocked = true;

        // Small knockback on both fighters
        const forwardA = V.forward(a.angle);
        const forwardB = V.forward(b.angle);
        a.velocity = V.add(a.velocity, V.mul(forwardA, -CONFIG.basePunchForce * CONFIG.clashKnockback));
        b.velocity = V.add(b.velocity, V.mul(forwardB, -CONFIG.basePunchForce * CONFIG.clashKnockback));

        internals.blocked[0] += 1;
        internals.blocked[1] += 1;
        continue;
      }

      // ── One extending vs one guarding → punch blocked by guard ──
      if (af.state === 'extending' && bf.state === 'guarding' && !af.hasHit && !bf.blocked) {
        af.hasHit = true;
        af.blocked = true;
        bf.blocked = true;
        internals.blocked[0] += 1;
        b.health.stamina = Math.max(0, b.health.stamina - 3);

        // Small pushback
        const forwardA = V.forward(a.angle);
        b.velocity = V.add(b.velocity, V.mul(forwardA, CONFIG.basePunchForce * 0.15));
        continue;
      }

      if (bf.state === 'extending' && af.state === 'guarding' && !bf.hasHit && !af.blocked) {
        bf.hasHit = true;
        bf.blocked = true;
        af.blocked = true;
        internals.blocked[1] += 1;
        a.health.stamina = Math.max(0, a.health.stamina - 3);

        const forwardB = V.forward(b.angle);
        a.velocity = V.add(a.velocity, V.mul(forwardB, CONFIG.basePunchForce * 0.15));
        continue;
      }

      // ── One extending vs one retracting → extending goes through (counter!) ──
      // The retracting arm can't block — it's pulling back, creating a hole
      if (af.state === 'extending' && bf.state === 'retracting' && !af.hasHit) {
        internals.countered[0] += 1;
        // Don't stop the extending fist — let it hit with counter bonus
      }
      if (bf.state === 'extending' && af.state === 'retracting' && !bf.hasHit) {
        internals.countered[1] += 1;
      }
    }
  }

  #resolvePunches(internals: StepInternals): void {
    this.#resolvePuncher(0, 1, internals);
    this.#resolvePuncher(1, 0, internals);
  }

  #resolvePuncher(attackerIndex: FighterIndex, defenderIndex: FighterIndex, internals: StepInternals): void {
    const attacker = this.#state.fighters[attackerIndex];
    const defender = this.#state.fighters[defenderIndex];
    const attackerGeometry = getFighterGeometry(attacker);
    const defenderGeometry = getFighterGeometry(defender);

    for (const fist of [attacker.leftFist, attacker.rightFist]) {
      if (!fist.active || fist.hasHit || fist.state === 'guarding') continue;

      const fistPosition = fist.side === 'left' ? attackerGeometry.leftFist : attackerGeometry.rightFist;

      if (circleOverlap(fistPosition, attacker.fistRadius, defenderGeometry.head, defender.headRadius)) {
        // Check if this was a counter-punch (opponent was retracting)
        const isCounter = this.#wasCounterHit(defender);
        this.#applyHit(attacker, defender, fist, 'head', internals, attackerIndex, isCounter);
        continue;
      }

      if (circleOverlap(fistPosition, attacker.fistRadius, defender.position, defender.bodyRadius)) {
        const isCounter = this.#wasCounterHit(defender);
        this.#applyHit(attacker, defender, fist, 'body', internals, attackerIndex, isCounter);
      }
    }
  }

  #wasCounterHit(defender: Fighter): boolean {
    // A counter-punch is when the defender was retracting (arm retreating)
    return defender.leftFist.state === 'retracting' || defender.rightFist.state === 'retracting';
  }

  #applyHit(
    attacker: Fighter,
    defender: Fighter,
    fist: Fist,
    target: 'head' | 'body',
    internals: StepInternals,
    attackerIndex: FighterIndex,
    isCounter: boolean = false
  ): void {
    const staminaScale = 0.55 + 0.45 * (attacker.health.stamina / attacker.health.staminaMax);
    const forward = V.forward(attacker.angle);
    const defenderIndex = attackerIndex === 0 ? 1 : 0;
    const counterMult = isCounter ? CONFIG.counterPunchBonus : 1.0;
    fist.hasHit = true;

    if (target === 'head') {
      const damage = 12 * staminaScale * counterMult;
      defender.health.headCurrent = Math.max(0, defender.health.headCurrent - damage * CONFIG.headCurrentDamageMultiplier);
      defender.health.headMax = Math.max(10, defender.health.headMax - damage * CONFIG.headMaxDamageMultiplier);
      defender.stunnedTicks = Math.max(defender.stunnedTicks, isCounter ? 16 : 10);
      internals.damage[attackerIndex] += damage;
      internals.headHits[attackerIndex] += 1;
    } else {
      const damage = 9 * staminaScale * counterMult;
      defender.health.bodyCurrent = Math.max(0, defender.health.bodyCurrent - damage * CONFIG.bodyDamageMultiplier);
      defender.health.stamina = Math.max(0, defender.health.stamina - damage * CONFIG.staminaDamageMultiplier);
      defender.stunnedTicks = Math.max(defender.stunnedTicks, isCounter ? 8 : 4);
      internals.damage[attackerIndex] += damage * 0.7;
      internals.bodyHits[attackerIndex] += 1;
    }

    const pushForce = CONFIG.basePunchForce * CONFIG.pushMultiplier * (isCounter ? 1.3 : 1.0);
    defender.velocity = V.add(defender.velocity, V.mul(forward, pushForce));
    defender.angularVelocity += (fist.side === 'left' ? -1 : 1) * CONFIG.basePunchForce * CONFIG.torqueMultiplier;
    attacker.velocity = V.sub(attacker.velocity, V.mul(forward, CONFIG.basePunchForce * 0.1));
    internals.damage[defenderIndex] -= target === 'head' ? 0.15 : 0.08;
  }

  #checkTerminal(): void {
    const [a, b] = this.#state.fighters;

    if (a.health.headCurrent <= 0 || a.health.bodyCurrent <= 0 || b.health.headCurrent <= 0 || b.health.bodyCurrent <= 0) {
      const aDead = a.health.headCurrent <= 0 || a.health.bodyCurrent <= 0;
      const bDead = b.health.headCurrent <= 0 || b.health.bodyCurrent <= 0;
      this.#state.done = true;
      this.#state.winner = aDead && !bDead ? 1 : 0;
      this.#state.reason = a.health.headCurrent <= 0 || b.health.headCurrent <= 0 ? 'head_ko' : 'body_ko';
      return;
    }

    const outsideA = V.len(a.position) + a.bodyRadius > CONFIG.ringRadius;
    const outsideB = V.len(b.position) + b.bodyRadius > CONFIG.ringRadius;
    if (outsideA || outsideB) {
      this.#state.done = true;
      if (outsideA && outsideB) {
        const marginA = V.len(a.position) + a.bodyRadius - CONFIG.ringRadius;
        const marginB = V.len(b.position) + b.bodyRadius - CONFIG.ringRadius;
        this.#state.winner = marginA > marginB ? 1 : 0;
      } else {
        this.#state.winner = outsideA ? 1 : 0;
      }
      this.#state.reason = 'ring_out';
    }
  }

  #rewards(internals: StepInternals): [number, number] {
    const rewards: [number, number] = [-0.001, -0.001];
    const [a, b] = this.#state.fighters;

    rewards[0] += internals.damage[0] * 0.03 - Math.max(0, internals.damage[1]) * 0.02;
    rewards[1] += internals.damage[1] * 0.03 - Math.max(0, internals.damage[0]) * 0.02;

    // Counter-punch bonus
    rewards[0] += internals.countered[0] * 0.05;
    rewards[1] += internals.countered[1] * 0.05;

    rewards[0] += this.#ringReward(a) - this.#ringReward(b) * 0.25;
    rewards[1] += this.#ringReward(b) - this.#ringReward(a) * 0.25;

    if (this.#state.done && this.#state.winner !== undefined) {
      rewards[this.#state.winner] += 10;
      rewards[this.#state.winner === 0 ? 1 : 0] -= 10;
    }

    return rewards;
  }

  #ringReward(fighter: Fighter): number {
    const normalizedDistance = V.len(fighter.position) / CONFIG.ringRadius;
    return -0.0008 * normalizedDistance;
  }

  #scoreForTimeout(fighter: Fighter): number {
    return fighter.health.headCurrent + fighter.health.bodyCurrent + fighter.health.stamina * 0.25 - V.len(fighter.position) * 0.01;
  }

  #result(rewards: [number, number], internals: StepInternals): StepResult {
    return {
      observations: [this.getObservation(0), this.getObservation(1)],
      rewards,
      done: this.#state.done,
      info: {
        tick: this.#state.tick,
        winner: this.#state.winner,
        reason: this.#state.reason,
        damage_dealt: internals.damage,
        head_hits: internals.headHits,
        body_hits: internals.bodyHits,
        blocked: internals.blocked,
        countered: internals.countered
      }
    };
  }
}

export function getFighterGeometry(fighter: Fighter): {
  body: Vec2;
  head: Vec2;
  leftFist: Vec2;
  rightFist: Vec2;
} {
  const forward = V.forward(fighter.angle);
  const right = V.right(fighter.angle);
  const fistPosition = (fist: Fist) => {
    const side = fist.side === 'left' ? -1 : 1;
    // Fists converge toward center as they extend (progress 0→1)
    // At rest (progress=0): full side offset
    // At full extension (progress=1): reduced side offset → punches land more centrally
    const convergence = fist.state === 'extending' || fist.state === 'retracting'
      ? 1 - fist.progress * 0.7   // at full extension, side offset is 30% of base
      : 1;
    return V.add(
      fighter.position,
      V.add(
        V.mul(forward, CONFIG.fistBaseForward + fist.progress * CONFIG.punchLength),
        V.mul(right, side * CONFIG.fistSideOffset * convergence)
      )
    );
  };

  return {
    body: fighter.position,
    head: V.add(fighter.position, V.mul(forward, CONFIG.headOffset)),
    leftFist: fistPosition(fighter.leftFist),
    rightFist: fistPosition(fighter.rightFist)
  };
}

function createFist(side: 'left' | 'right'): Fist {
  return {
    side,
    state: 'idle',
    progress: 0,
    velocity: 0,
    active: false,
    cooldownTicks: 0,
    hasHit: false,
    blocked: false
  };
}

function createFighter(id: 'alfa' | 'beta', position: Vec2, angle: number): Fighter {
  return {
    id,
    position,
    velocity: V.zero(),
    angle,
    angularVelocity: 0,
    bodyRadius: CONFIG.bodyRadius,
    headRadius: CONFIG.headRadius,
    fistRadius: CONFIG.fistRadius,
    bodyMass: CONFIG.bodyMass,
    health: {
      headCurrent: CONFIG.headMax,
      headMax: CONFIG.headMax,
      bodyCurrent: CONFIG.bodyMax,
      bodyMax: CONFIG.bodyMax,
      stamina: CONFIG.staminaMax,
      staminaMax: CONFIG.staminaMax
    },
    leftFist: createFist('left'),
    rightFist: createFist('right'),
    stunnedTicks: 0,
    cooldownTicks: 0,
    score: 0
  };
}

function circleOverlap(a: Vec2, radiusA: number, b: Vec2, radiusB: number): boolean {
  const minDistance = radiusA + radiusB;
  return V.len2(V.sub(a, b)) <= minDistance * minDistance;
}

function normalizeAngle(angle: number): number {
  let result = angle;
  while (result <= -Math.PI) result += Math.PI * 2;
  while (result > Math.PI) result -= Math.PI * 2;
  return result;
}

function fistStateValue(fist: Fist): number {
  switch (fist.state) {
    case 'idle':
      return 0;
    case 'extending':
      return 0.25;
    case 'retracting':
      return 0.50;
    case 'guarding':
      return 0.75;
    case 'cooldown':
      return 1;
  }
}