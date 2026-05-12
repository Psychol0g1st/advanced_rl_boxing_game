// Core 2D vector type used throughout the physics and rendering layers.
export type Vec2 = {
  x: number;
  y: number;
};

// Fighter fist state machine.
export type FistState = 'idle' | 'extending' | 'retracting' | 'cooldown' | 'guarding';

export type Fist = {
  side: 'left' | 'right';
  state: FistState;
  progress: number; // 0 = base, 1 = fully extended
  velocity: number;
  active: boolean;
  cooldownTicks: number;
  hasHit: boolean;
  blocked: boolean;  // true if last hit was blocked by guard/clash
};

// Fighter health and stamina.
export type FighterHealth = {
  headCurrent: number;
  headMax: number;
  bodyCurrent: number;
  bodyMax: number;
  stamina: number;
  staminaMax: number;
};

// One fighter's full simulation state.
export type FighterStyle = 'brawler' | 'counter' | 'evasive' | 'sumo';

export type Fighter = {
  id: 'alfa' | 'beta';

  position: Vec2;
  velocity: Vec2;

  angle: number; // facing direction in radians
  angularVelocity: number;

  bodyRadius: number;
  headRadius: number;
  fistRadius: number;

  bodyMass: number;

  health: FighterHealth;

  leftFist: Fist;
  rightFist: Fist;

  stunnedTicks: number;
  cooldownTicks: number;

  score: number;
};

// Discrete action space for a single fighter.
export enum Action {
  Idle = 0,

  MoveForward = 1,
  MoveBackward = 2,
  MoveLeft = 3,
  MoveRight = 4,

  TurnLeft = 5,
  TurnRight = 6,

  PunchLeft = 7,
  PunchRight = 8,

  MoveForwardTurnLeft = 9,
  MoveForwardTurnRight = 10,
  MoveBackwardTurnLeft = 11,
  MoveBackwardTurnRight = 12,

  Block = 13
}

export const ACTION_NAMES: Record<Action, string> = {
  [Action.Idle]: 'Idle',
  [Action.MoveForward]: 'MoveForward',
  [Action.MoveBackward]: 'MoveBackward',
  [Action.MoveLeft]: 'MoveLeft',
  [Action.MoveRight]: 'MoveRight',
  [Action.TurnLeft]: 'TurnLeft',
  [Action.TurnRight]: 'TurnRight',
  [Action.PunchLeft]: 'PunchLeft',
  [Action.PunchRight]: 'PunchRight',
  [Action.MoveForwardTurnLeft]: 'MoveForwardTurnLeft',
  [Action.MoveForwardTurnRight]: 'MoveForwardTurnRight',
  [Action.MoveBackwardTurnLeft]: 'MoveBackwardTurnLeft',
  [Action.MoveBackwardTurnRight]: 'MoveBackwardTurnRight',
  [Action.Block]: 'Block'
};

// Global fight state returned by the environment.
export type FightState = {
  fighters: [Fighter, Fighter];
  tick: number;
  maxTicks: number;
  done: boolean;
  winner?: 0 | 1;
  reason?: 'ring_out' | 'head_ko' | 'body_ko' | 'timeout';
};

// Ego-centric observation vector for one fighter.
export type Observation = number[];

// Result of a single environment step.
export type StepResult = {
  observations: [Observation, Observation];
  rewards: [number, number];
  done: boolean;
  info: {
    winner?: 0 | 1;
    reason?: 'ring_out' | 'head_ko' | 'body_ko' | 'timeout';
    tick: number;
    damage_dealt: [number, number];
    head_hits: [number, number];
    body_hits: [number, number];
    blocked: [number, number];
    countered: [number, number];
    is_counter?: boolean;
  };
};

// Lightweight snapshot sent from SceneCanvas to the page for header display.
export type GameUpdate = {
  paused: boolean;
  tick: number;
  alfaWins: number;
  betaWins: number;
  lastOutcome: string;
  alfa: { headCurrent: number; headMax: number; bodyCurrent: number; bodyMax: number; stamina: number };
  beta:  { headCurrent: number; headMax: number; bodyCurrent: number; bodyMax: number; stamina: number };
};
