Below is an implementation-ready specification for a **simplified 2D boxing/sumo RL environment** inspired by the transcript and screenshot. The original video describes a minimalist combat simulation where two agents win either by **pushing the opponent outside a circular ring** or by **knocking them out**, with bodies, forward-shifted heads, fists, inertia, stamina/consciousness bars, and a simple “stimulus → reaction” fighter brain. 

# 1. Core project idea

You are building a **top-down 2D combat arena**:

**Game type:** boxing + sumo hybrid
**Agents:** 2 circular fighters
**Win conditions:**

1. Push opponent outside the ring.
2. Knock opponent out through head/body damage.
3. Optional: win by timeout via score.

The visual design can stay very close to the screenshot:

* Large white circular ring.
* Beige/gray outer background.
* Two colored agents.
* Each agent has:

  * Main body circle.
  * Head circle slightly in front of body.
  * Left and right fist circles.
  * Two small status bars on the body/head.
* Minimal outlines, pastel colors, clean 2D look.

# 2. Main simplification compared to the video

The video’s original logic uses a custom “memory table” of stimulus-reaction pairs, mirrored situations, ratings, sequence tables, and handcrafted evaluation. For your RL version, you can simplify this strongly.

Instead of this:

```text
stimulus → search similar memory row → execute stored action sequence → update row rating
```

Use this:

```text
observation → neural network policy → action → physics step → reward
```

So the **environment** simulates the fight.
The **RL agent** learns which actions to take.

Keep the good ideas from the video:

* Circular ring.
* Two fighters.
* Inertia.
* Rotating bodies.
* Fists that extend and retract.
* Head/body damage.
* Stamina.
* Knockout.
* Push-out win condition.
* Ego-centric observations.

Remove or simplify at first:

* No complex six-column action-combo memory.
* No custom table rating system.
* No genetic algorithm in the first version.
* No complicated “loss of reality” timer at first.
* No detailed arm-arm rotational physics at first.
* No long combo commitment until basic training works.

# 3. Environment overview

## 3.1 World coordinate system

Use a 2D plane.

Recommended coordinate system:

```ts
x: horizontal position
y: vertical position
angle: fighter facing direction in radians
```

Ring center:

```ts
ringCenter = { x: 0, y: 0 }
ringRadius = 500
```

A fighter is outside the ring when:

```ts
distance(fighter.body.position, ringCenter) + fighter.bodyRadius > ringRadius
```

For Babylon.js, you can render this in a top-down orthographic camera. Internally, keep your simulation in 2D math. Babylon should be mostly for rendering, not physics.

# 4. Entities

## 4.1 Fighter

Each fighter has:

```ts
type Fighter = {
  id: "blue" | "red";

  position: Vec2;
  velocity: Vec2;

  angle: number;
  angularVelocity: number;

  bodyRadius: number;
  headRadius: number;
  fistRadius: number;

  bodyMass: number;

  health: {
    headCurrent: number;
    headMax: number;
    bodyCurrent: number;
    bodyMax: number;
    stamina: number;
    staminaMax: number;
  };

  leftFist: Fist;
  rightFist: Fist;

  stunnedTicks: number;
  cooldownTicks: number;

  score: number;
};
```

## 4.2 Fist

A fist is not free-moving. It moves along a fixed line relative to the fighter’s facing direction.

```ts
type Fist = {
  side: "left" | "right";

  state: "idle" | "extending" | "retracting" | "cooldown";

  progress: number; 
  // 0 = base position
  // 1 = fully extended

  velocity: number;

  active: boolean;

  cooldownTicks: number;
};
```

In the video, fists move along fixed straight paths, become inactive on return, and only meaningfully collide while attacking. That is a good rule to keep. 

# 5. Fighter geometry

Each fighter has four main collision points:

```text
body center
head center
left fist center
right fist center
```

## 5.1 Facing vector

```ts
forward = {
  x: Math.cos(angle),
  y: Math.sin(angle)
}
```

## 5.2 Right vector

```ts
right = {
  x: -Math.sin(angle),
  y: Math.cos(angle)
}
```

## 5.3 Head position

The head is offset forward from the body.

```ts
headPosition = position + forward * headOffset
```

Example:

```ts
headOffset = bodyRadius * 0.55
```

## 5.4 Fist base positions

Left and right fists start slightly forward and to the side.

```ts
leftFistBase =
  position +
  forward * fistBaseForward -
  right * fistSideOffset

rightFistBase =
  position +
  forward * fistBaseForward +
  right * fistSideOffset
```

## 5.5 Fist extended positions

When a fist punches, it moves forward.

```ts
fistPosition =
  fistBasePosition +
  forward * punchLength * fist.progress
```

Example values:

```ts
bodyRadius = 32
headRadius = 20
fistRadius = 10
headOffset = 26
fistBaseForward = 26
fistSideOffset = 22
punchLength = 55
```

# 6. Actions

You need actions that are simple enough for RL but expressive enough for fighting.

## 6.1 Recommended first action space

Use a discrete action space:

```ts
enum Action {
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
```

This is easier than giving the network several simultaneous buttons.

Later, you can upgrade to a multi-discrete action:

```ts
movement: idle / forward / backward / strafeLeft / strafeRight
rotation: none / left / right
leftPunch: no / yes
rightPunch: no / yes
```

But for the first version, use one discrete action.

# 7. Physics

Use a fixed timestep.

```ts
dt = 1 / 60
```

Every simulation step:

```text
1. Read actions.
2. Apply movement/rotation acceleration.
3. Update velocities.
4. Apply friction/damping.
5. Update positions and angles.
6. Update fists.
7. Detect collisions.
8. Apply punch effects.
9. Apply body pushing.
10. Update stamina/health recovery.
11. Check terminal conditions.
12. Return observation, reward, done.
```

## 7.1 Movement

Agents do not instantly teleport. They accelerate.

```ts
velocity += moveDirection * moveAcceleration * dt
velocity = clampMagnitude(velocity, maxSpeed)
position += velocity * dt
velocity *= linearDamping
```

Example:

```ts
moveAcceleration = 900
maxSpeed = 180
linearDamping = 0.92
```

## 7.2 Rotation

```ts
angularVelocity += turnDirection * angularAcceleration * dt
angularVelocity = clamp(angularVelocity, -maxAngularSpeed, maxAngularSpeed)
angle += angularVelocity * dt
angularVelocity *= angularDamping
```

Example:

```ts
angularAcceleration = 12
maxAngularSpeed = 5
angularDamping = 0.88
```

## 7.3 Stamina affects movement

When stamina is low, the fighter moves and punches more slowly.

```ts
staminaFactor = clamp(stamina / staminaMax, 0.3, 1.0)

effectiveMaxSpeed = maxSpeed * staminaFactor
effectivePunchSpeed = punchSpeed * staminaFactor
```

This keeps exhausted fighters alive but weak.

# 8. Punch system

## 8.1 Punch states

A punch has four phases:

```text
idle → extending → retracting → cooldown → idle
```

Only the **extending** phase is dangerous.

```ts
fist.active = fist.state === "extending"
```

## 8.2 Punch update

```ts
if state === "extending":
  progress += punchExtendSpeed * dt
  if progress >= 1:
    progress = 1
    state = "retracting"

if state === "retracting":
  progress -= punchRetractSpeed * dt
  if progress <= 0:
    progress = 0
    state = "cooldown"

if state === "cooldown":
  cooldownTicks--
  if cooldownTicks <= 0:
    state = "idle"
```

Example:

```ts
punchExtendTicks = 8
punchRetractTicks = 10
punchCooldownTicks = 6
```

## 8.3 Punch cost

Each punch costs stamina immediately.

```ts
stamina -= punchStaminaCost
```

Example:

```ts
punchStaminaCost = 8
```

If stamina is too low, the punch can still happen but slower and weaker.

## 8.4 Hit detection

Check active fist against opponent’s:

```text
head circle
body circle
active fists
```

Collision rule:

```ts
distance(fist.position, target.position) < fistRadius + targetRadius
```

## 8.5 Hit force

A simple formula:

```ts
punchForce =
  basePunchForce *
  fist.progress *
  staminaFactor *
  alignmentFactor
```

Where:

```ts
alignmentFactor = dot(fighter.forward, directionFromFistToTarget)
```

Clamp:

```ts
alignmentFactor = clamp(alignmentFactor, 0, 1)
```

This keeps the video’s idea: a punch is stronger when the fist is moving toward the target center. 

## 8.6 Head hit

Head hits should damage consciousness strongly.

```ts
opponent.headCurrent -= punchForce * headCurrentDamageMultiplier
opponent.headMax -= punchForce * headMaxDamageMultiplier
opponent.stunnedTicks += punchForce * stunMultiplier
```

Example:

```ts
headCurrentDamageMultiplier = 1.0
headMaxDamageMultiplier = 0.2
stunMultiplier = 0.4
```

Knockout:

```ts
if opponent.headCurrent <= 0:
  done = true
  winner = attacker
  reason = "head_ko"
```

## 8.7 Body hit

Body hits reduce body health and stamina.

```ts
opponent.bodyCurrent -= punchForce * bodyDamageMultiplier
opponent.stamina -= punchForce * staminaDamageMultiplier
```

Example:

```ts
bodyDamageMultiplier = 0.7
staminaDamageMultiplier = 0.8
```

Knockout/exhaustion:

```ts
if opponent.bodyCurrent <= 0:
  done = true
  winner = attacker
  reason = "body_ko"
```

## 8.8 Push effect

Every successful hit pushes the opponent.

```ts
pushDirection = normalize(opponent.position - attacker.position)
opponent.velocity += pushDirection * punchForce * pushMultiplier
```

Example:

```ts
pushMultiplier = 2.5
```

## 8.9 Rotation effect

If the hit lands off-center, rotate the opponent.

```ts
torque = cross(hitOffsetFromOpponentCenter, pushDirection) * punchForce
opponent.angularVelocity += torque * torqueMultiplier
```

Simpler first version:

```ts
if hit on left side:
  opponent.angularVelocity += punchForce * 0.02
if hit on right side:
  opponent.angularVelocity -= punchForce * 0.02
```

## 8.10 Blocking

If a punch hits the opponent’s active fist, count it as blocked.

```ts
if activeFist hits opponent.activeFist:
  cancel both punches
  small rotation/push to both fighters
  reward blocker slightly
```

Simplified:

```ts
attacker.fist.state = "retracting"
defender.fist.state = "retracting"
```

Reward:

```ts
attackerReward -= 0.02
defenderReward += 0.03
```

# 9. Body collision and pushing

Fighters should not pass through each other.

If body circles overlap:

```ts
overlap = bodyRadiusA + bodyRadiusB - distance(A.position, B.position)
normal = normalize(B.position - A.position)
```

Separate:

```ts
A.position -= normal * overlap * 0.5
B.position += normal * overlap * 0.5
```

Apply push impulse:

```ts
relativeVelocity = B.velocity - A.velocity
push = dot(relativeVelocity, normal)

if push < 0:
  impulse = -push * collisionElasticity
  A.velocity -= normal * impulse * 0.5
  B.velocity += normal * impulse * 0.5
```

This creates the sumo part of the game.

# 10. Health, stamina, and recovery

The video uses two upper indicators for consciousness and two lower indicators for physical state/energy. You can simplify that into:

```ts
headCurrent
headMax
bodyCurrent
bodyMax
stamina
staminaMax
```

## 10.1 Recovery

If not hit recently:

```ts
headCurrent += headRecoveryRate * dt
bodyCurrent += bodyRecoveryRate * dt
stamina += staminaRecoveryRate * dt
```

Clamp:

```ts
headCurrent <= headMax
bodyCurrent <= bodyMax
stamina <= staminaMax
```

Example:

```ts
headRecoveryRate = 4
bodyRecoveryRate = 2
staminaRecoveryRate = 12
```

Head recovery should be slower than stamina recovery.

## 10.2 Stun

When stunned:

```ts
if stunnedTicks > 0:
  stunnedTicks--
  ignore or weaken action
```

Simplified stun effect:

```ts
movement *= 0.2
turning *= 0.2
cannot start new punch
```

This replaces the video’s more complex “lost connection with reality” mechanic. 

# 11. Ring-out logic

A fighter loses if its body center plus radius is outside the ring.

```ts
distanceFromCenter = length(fighter.position - ringCenter)

if distanceFromCenter + fighter.bodyRadius > ringRadius:
  done = true
  winner = opponent
  reason = "ring_out"
```

Optional softer rule:

```ts
if outside for more than 15 ticks:
  ring_out
```

This prevents tiny accidental boundary touches from ending the match too abruptly.

# 12. Episode setup

At reset:

```text
1. Place both fighters near the center.
2. Put them on opposite sides.
3. Face them roughly toward each other.
4. Add random offset and random angle noise.
5. Reset health, stamina, fists, velocity, rewards.
```

Example:

```ts
fighterA.position = { x: -120 + random(-20, 20), y: random(-40, 40) }
fighterB.position = { x:  120 + random(-20, 20), y: random(-40, 40) }

fighterA.angle = 0 + random(-0.3, 0.3)
fighterB.angle = Math.PI + random(-0.3, 0.3)
```

The transcript also describes training fights starting from randomized but structured initial positions so every sparring episode is slightly different. 

# 13. Observation space for RL

Use ego-centric observations: each fighter sees the world relative to itself.

The video’s original stimulus uses eight numbers: angle and distance to ring center, angle and distance to opponent, opponent-relative angle, both angular velocities, and closing speed. 

For RL, expand that slightly.

## 13.1 Recommended observation vector

For each agent:

```ts
[
  // Ring
  sin(angleToRingCenter),
  cos(angleToRingCenter),
  distanceToRingCenter / ringRadius,

  // Opponent
  sin(angleToOpponent),
  cos(angleToOpponent),
  distanceToOpponent / ringRadius,

  // Facing relationship
  sin(opponentFacingRelativeAngle),
  cos(opponentFacingRelativeAngle),

  // Velocities
  selfVelocityForward / maxSpeed,
  selfVelocityRight / maxSpeed,
  selfAngularVelocity / maxAngularSpeed,

  opponentVelocityTowardSelf / maxSpeed,
  opponentAngularVelocity / maxAngularSpeed,
  closingSpeed / maxSpeed,

  // Self health
  selfHeadCurrent / selfHeadMax,
  selfHeadMax / 100,
  selfBodyCurrent / selfBodyMax,
  selfBodyMax / 100,
  selfStamina / selfStaminaMax,

  // Opponent estimated health
  opponentHeadCurrent / opponentHeadMax,
  opponentBodyCurrent / opponentBodyMax,
  opponentStamina / opponentStaminaMax,

  // Fist states
  selfLeftFistProgress,
  selfRightFistProgress,
  opponentLeftFistProgress,
  opponentRightFistProgress,

  selfLeftFistActive ? 1 : 0,
  selfRightFistActive ? 1 : 0,
  opponentLeftFistActive ? 1 : 0,
  opponentRightFistActive ? 1 : 0,

  // Stun/cooldown
  selfStunnedTicks / maxStunTicks,
  opponentStunnedTicks / maxStunTicks
]
```

This gives around 30–35 features, which is still small enough for PPO/self-play training.

# 14. Reward design

Use both terminal rewards and small shaped rewards.

## 14.1 Terminal rewards

```ts
win:  +1.0
loss: -1.0
draw:  0.0
```

Reasons:

```ts
ring_out
head_ko
body_ko
timeout
```

## 14.2 Hit rewards

```ts
successfulHeadHit: +0.08 * normalizedDamage
successfulBodyHit: +0.05 * normalizedDamage
blockedOpponentPunch: +0.02
gotHit: -0.05 * normalizedDamage
```

## 14.3 Ring control reward

Reward staying near the center and pushing the opponent toward the edge.

```ts
selfEdgeDanger = distance(self.position, center) / ringRadius
oppEdgeDanger = distance(opponent.position, center) / ringRadius

ringReward = 0.002 * (oppEdgeDanger - selfEdgeDanger)
```

## 14.4 Facing reward

Small reward for facing opponent.

```ts
facingReward = 0.001 * dot(self.forward, directionToOpponent)
```

Do not make this too large, or agents may just stare at each other.

## 14.5 Stamina reward/cost

```ts
punchCost: -0.005 when starting punch
lowStaminaPenalty: -0.001 if stamina < 20%
```

## 14.6 Anti-stalling penalty

```ts
eachStepPenalty = -0.0005
```

This encourages action.

## 14.7 Total reward example

```ts
reward =
  terminalReward
  + hitReward
  + blockReward
  + ringReward
  + facingReward
  - punchCost
  - stepPenalty
```

# 15. RL training plan

## 15.1 Recommended architecture

Use two layers:

```text
Simulation core:
  TypeScript or Python
  deterministic
  headless-capable
  fast

Visualization:
  Babylon.js
  reads simulation state
  renders fight
```

For serious RL training, I recommend implementing the training environment in Python using a Gymnasium-like API, then using Babylon.js only for visualization/replay.

However, if you want the game itself in Babylon.js first, then build the simulation core in TypeScript with no dependency on rendering:

```text
/src/sim/FightEnv.ts
/src/sim/Fighter.ts
/src/sim/Physics.ts
/src/sim/Rewards.ts
/src/render/BabylonRenderer.ts
```

This allows you to later port the same logic to Python or run it headless in Node.js.

## 15.2 Training stages

### Stage 1: Movement only

Disable punching.

Goal:

```text
learn to stay inside ring
learn to push opponent
```

Rewards:

```text
+ ring center control
+ opponent near edge
+ win by ring-out
```

### Stage 2: Punching dummy

One agent is static or scripted.

Goal:

```text
learn to face opponent
learn punch range
learn head/body hit
```

### Stage 3: Scripted opponent

Opponent follows simple rules:

```text
move toward player
turn toward player
punch when close
```

Goal:

```text
learn defense, spacing, ring control
```

### Stage 4: Self-play

Both agents use current or past versions of the policy.

Use a pool:

```text
current_policy
past_policy_1
past_policy_2
past_policy_3
random_policy
scripted_policy
```

This prevents the agent from overfitting to only one opponent style.

### Stage 5: Tournament evaluation

Evaluate every saved policy against many previous policies.

Metrics:

```text
win rate
KO rate
ring-out rate
average damage dealt
average damage received
average stamina remaining
average episode length
```

# 16. Babylon.js environment development spec

## 16.1 Scene layout

Use:

```text
orthographic camera
top-down view
one circular ring mesh
two fighter groups
GUI overlay for bars/debug
```

Recommended Babylon objects:

```text
Ring:
  large flat disc or circle mesh

Fighter:
  TransformNode root
  body circle
  head circle
  left fist circle
  right fist circle
  health bars
```

## 16.2 Rendering structure

```ts
class BabylonFightRenderer {
  scene: BABYLON.Scene;

  ringMesh: BABYLON.Mesh;

  fighterViews: Map<string, FighterView>;

  renderState(state: FightState) {
    updateRing();
    updateFighter("blue", state.fighters[0]);
    updateFighter("red", state.fighters[1]);
  }
}
```

## 16.3 Minimal visual style

Use the screenshot as reference:

```text
background: warm gray
ring: off-white
ring outline: dark gray
fighter A: blue/purple
fighter B: pink/red
fists: smaller circles
inactive fists: opacity 0.35
active fists: opacity 1.0
stunned head: light gray overlay
```

## 16.4 Status bars

Each fighter can show two bars:

```text
top bar: head/consciousness
bottom bar: stamina/body
```

Simplified display:

```text
green bar = stamina
white/blue/pink bar = head health
```

# 17. Environment API

Design the environment like this:

```ts
class FightEnv {
  reset(seed?: number): Observation[] {
    // returns observation for fighter A and fighter B
  }

  step(actions: [Action, Action]): StepResult {
    // applies both actions simultaneously
  }

  getState(): FightState {
    // full state for rendering/debugging
  }

  getObservation(fighterIndex: 0 | 1): number[] {
    // partial/ego-centric observation
  }
}
```

Step result:

```ts
type StepResult = {
  observations: [number[], number[]];
  rewards: [number, number];
  done: boolean;
  info: {
    winner?: 0 | 1;
    reason?: "ring_out" | "head_ko" | "body_ko" | "timeout";
    tick: number;
  };
};
```

# 18. Suggested first parameter set

```ts
const CONFIG = {
  dt: 1 / 60,
  maxEpisodeTicks: 60 * 60,

  ringRadius: 500,

  bodyRadius: 32,
  headRadius: 19,
  fistRadius: 10,

  bodyMass: 1,

  headOffset: 27,
  fistBaseForward: 24,
  fistSideOffset: 22,
  punchLength: 58,

  moveAcceleration: 900,
  maxSpeed: 180,
  linearDamping: 0.92,

  angularAcceleration: 12,
  maxAngularSpeed: 5,
  angularDamping: 0.88,

  punchExtendTicks: 8,
  punchRetractTicks: 10,
  punchCooldownTicks: 6,

  basePunchForce: 28,
  pushMultiplier: 2.5,
  torqueMultiplier: 0.02,

  punchStaminaCost: 8,
  staminaRecoveryRate: 12,

  headMax: 100,
  bodyMax: 100,
  staminaMax: 100,

  headRecoveryRate: 4,
  bodyRecoveryRate: 2,

  headCurrentDamageMultiplier: 1.0,
  headMaxDamageMultiplier: 0.2,

  bodyDamageMultiplier: 0.7,
  staminaDamageMultiplier: 0.8,

  maxStunTicks: 60
};
```

# 19. Minimal first version checklist

Build in this order:

```text
1. Draw ring.
2. Draw two circular fighters.
3. Add movement and rotation.
4. Add body collision.
5. Add ring-out detection.
6. Add fists.
7. Add punch extension/retraction.
8. Add hit detection.
9. Add health/stamina.
10. Add reward calculation.
11. Add reset/step API.
12. Add random agent.
13. Add scripted agent.
14. Add RL training wrapper.
15. Add replay viewer in Babylon.js.
```

# 20. Important design recommendation

Do **not** start with the full complexity from the video. Start with this smaller system:

```text
2 agents
1 circular ring
body collision
left/right punch
head/body damage
stamina
ring-out
simple observation vector
discrete action space
PPO/self-play training
```

Once that works, add complexity:

```text
active fist blocking
stun delay
combo actions
different fighter archetypes
tournament ranking
genetic evolution
memory-table baseline agent
```

This gives you a clean path from **playable 2D Babylon.js prototype** to **trainable RL environment** without getting trapped in physics and AI complexity too early.
