import { CONFIG } from './Config.js';
import { V, resolveCircleCollision, type Vec2 } from './Physics.js';
import { Action, type Fighter, type FightState, type Fist, type Observation, type StepResult } from '../types.js';

export type FighterIndex = 0 | 1;

type StepInternals = {
  damage: [number, number];
  headHits: [number, number];
  bodyHits: [number, number];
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
      const emptyInternals: StepInternals = { damage: [0, 0], headHits: [0, 0], bodyHits: [0, 0] };
      return this.#result([0, 0], emptyInternals);
    }

    const internals: StepInternals = {
      damage: [0, 0],
      headHits: [0, 0],
      bodyHits: [0, 0]
    };

    this.#applyAction(this.#state.fighters[0], this.#coerceAction(actions[0]));
    this.#applyAction(this.#state.fighters[1], this.#coerceAction(actions[1]));

    for (const fighter of this.#state.fighters) {
      this.#advanceFighter(fighter);
      this.#advanceFist(fighter.leftFist);
      this.#advanceFist(fighter.rightFist);
    }

    this.#resolveBodyCollision();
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
      this.#state.done ? 1 : 0
    ];

    return obs.map((value) => Number.isFinite(value) ? V.clamp(value, -1, 1) : 0);
  }

  getFighterGeometry(fighter: Fighter) {
    return getFighterGeometry(fighter);
  }

  scriptedAction(index: FighterIndex): Action {
    const self = this.#state.fighters[index];
    const opponent = this.#state.fighters[index === 0 ? 1 : 0];
    const rel = V.sub(opponent.position, self.position);
    const forward = V.forward(self.angle);
    const distance = V.len(rel);
    const signedAngle = Math.atan2(V.cross(forward, rel), V.dot(forward, rel));

    if (self.stunnedTicks > 0) return Action.Idle;
    if (Math.abs(signedAngle) > 0.22) return signedAngle > 0 ? Action.TurnLeft : Action.TurnRight;
    if (distance > 95) return Action.MoveForward;
    if (distance < 58) return Action.MoveBackward;
    return this.#rng.next() < 0.5 ? Action.PunchLeft : Action.PunchRight;
  }

  #createInitialState(seed: number): FightState {
    this.#rng = new SeededRandom(seed);
    const jitter = () => this.#rng.range(-8, 8);

    return {
      fighters: [
        createFighter('blue', { x: -90 + jitter(), y: jitter() }, 0),
        createFighter('red', { x: 90 + jitter(), y: jitter() }, Math.PI)
      ],
      tick: 0,
      maxTicks: CONFIG.maxEpisodeTicks,
      done: false
    };
  }

  #coerceAction(action: Action | number): Action {
    return Number.isInteger(action) && action >= Action.Idle && action <= Action.MoveBackwardTurnRight
      ? action as Action
      : Action.Idle;
  }

  #applyAction(fighter: Fighter, action: Action): void {
    if (fighter.stunnedTicks > 0) return;

    const forward = V.forward(fighter.angle);
    const right = V.right(fighter.angle);
    let acceleration = V.zero();
    let turn = 0;

    switch (action) {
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

    if (V.len2(acceleration) > 0) {
      fighter.velocity = V.add(
        fighter.velocity,
        V.mul(V.normalize(acceleration), CONFIG.moveAcceleration * CONFIG.dt)
      );
      fighter.velocity = V.clampMagnitude(fighter.velocity, CONFIG.maxSpeed);
    }

    if (turn !== 0) {
      fighter.angularVelocity += turn * CONFIG.angularAcceleration * CONFIG.dt;
      fighter.angularVelocity = V.clamp(fighter.angularVelocity, -CONFIG.maxAngularSpeed, CONFIG.maxAngularSpeed);
    }
  }

  #tryPunch(fighter: Fighter, fist: Fist): void {
    if (fist.state !== 'idle') return;
    if (fighter.health.stamina < CONFIG.punchStaminaCost) return;

    fighter.health.stamina = Math.max(0, fighter.health.stamina - CONFIG.punchStaminaCost);
    fist.state = 'extending';
    fist.progress = 0;
    fist.velocity = CONFIG.punchExtendSpeed;
    fist.active = true;
    fist.cooldownTicks = 0;
    fist.hasHit = false;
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
      if (!fist.active || fist.hasHit) continue;
      const fistPosition = fist.side === 'left' ? attackerGeometry.leftFist : attackerGeometry.rightFist;

      if (circleOverlap(fistPosition, attacker.fistRadius, defenderGeometry.head, defender.headRadius)) {
        this.#applyHit(attacker, defender, fist, 'head', internals, attackerIndex);
        continue;
      }

      if (circleOverlap(fistPosition, attacker.fistRadius, defender.position, defender.bodyRadius)) {
        this.#applyHit(attacker, defender, fist, 'body', internals, attackerIndex);
      }
    }
  }

  #applyHit(
    attacker: Fighter,
    defender: Fighter,
    fist: Fist,
    target: 'head' | 'body',
    internals: StepInternals,
    attackerIndex: FighterIndex
  ): void {
    const staminaScale = 0.55 + 0.45 * (attacker.health.stamina / attacker.health.staminaMax);
    const forward = V.forward(attacker.angle);
    const defenderIndex = attackerIndex === 0 ? 1 : 0;
    fist.hasHit = true;

    if (target === 'head') {
      const damage = 12 * staminaScale;
      defender.health.headCurrent = Math.max(0, defender.health.headCurrent - damage * CONFIG.headCurrentDamageMultiplier);
      defender.health.headMax = Math.max(10, defender.health.headMax - damage * CONFIG.headMaxDamageMultiplier);
      defender.stunnedTicks = Math.max(defender.stunnedTicks, 10);
      internals.damage[attackerIndex] += damage;
      internals.headHits[attackerIndex] += 1;
    } else {
      const damage = 9 * staminaScale;
      defender.health.bodyCurrent = Math.max(0, defender.health.bodyCurrent - damage * CONFIG.bodyDamageMultiplier);
      defender.health.stamina = Math.max(0, defender.health.stamina - damage * CONFIG.staminaDamageMultiplier);
      defender.stunnedTicks = Math.max(defender.stunnedTicks, 4);
      internals.damage[attackerIndex] += damage * 0.7;
      internals.bodyHits[attackerIndex] += 1;
    }

    defender.velocity = V.add(defender.velocity, V.mul(forward, CONFIG.basePunchForce * CONFIG.pushMultiplier));
    defender.angularVelocity += (fist.side === 'left' ? -1 : 1) * CONFIG.basePunchForce * CONFIG.torqueMultiplier;
    attacker.velocity = V.sub(attacker.velocity, V.mul(forward, CONFIG.basePunchForce * 0.3));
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
        body_hits: internals.bodyHits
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
    return V.add(
      fighter.position,
      V.add(
        V.mul(forward, CONFIG.fistBaseForward + fist.progress * CONFIG.punchLength),
        V.mul(right, side * CONFIG.fistSideOffset)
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
    hasHit: false
  };
}

function createFighter(id: 'blue' | 'red', position: Vec2, angle: number): Fighter {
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
      return 0.33;
    case 'retracting':
      return 0.66;
    case 'cooldown':
      return 1;
  }
}
