// Core 2D vector type used throughout the physics and rendering layers.
export type Vec2 = {
  x: number;
  y: number;
};

// Fighter fist state machine.
export type FistState = 'idle' | 'extending' | 'retracting' | 'cooldown';

export type Fist = {
  side: 'left' | 'right';
  state: FistState;
  progress: number; // 0 = base, 1 = fully extended
  velocity: number;
  active: boolean;
  cooldownTicks: number;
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
export type Fighter = {
  id: 'blue' | 'red';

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
  MoveBackwardTurnRight = 12
}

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
  };
};
