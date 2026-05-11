"""
Phase 1 — Tactical Foundation Reward Shaper

Teaches the agent to fight like a boxer, not a button-masher.
Core principles: face the opponent, don't spam attacks, use movement,
block/counter, and fight at the right distance.

Observation indices (from FightEnv.getObservation):
    0:  fwd_velocity          1:  right_velocity
    2:  angular_velocity      3:  rel_fwd (opponent relative, forward)
    4:  rel_right             5:  dist / (ringRadius * 2)
    6:  sin(angleToOpponent)  7:  cos(angleToOpponent)
    8:  sin(relativeFacing)   9:  cos(relativeFacing)
    10: relVel_fwd            11: relVel_right
    12: self_head_health      13: self_body_health
    14: self_stamina          15: opp_head_health
    16: opp_body_health       17: opp_stamina
    18: self_left_progress    19: self_left_state
    20: self_left_active      21: self_right_progress
    22: self_right_state      23: self_right_active
    24: opp_left_progress     25: opp_left_state
    26: opp_left_active       27: opp_right_progress
    28: opp_right_state       29: opp_right_active
    30: ringDistance           31: self_stunned_ticks
    32: opp_stunned_ticks     33: tick / maxTicks
    34: done
    35: selfGuarding           36: oppGuarding

Fist state values: 0=idle, 0.25=extending, 0.5=retracting,
                   0.75=guarding, 1.0=cooldown
"""

from __future__ import annotations

import numpy as np


# ── Punch-spam detector ────────────────────────────────────────────

class PunchCooldownTracker:
    """Tracks consecutive punch attempts to penalize spam.

    A punch is "spammed" when the agent throws another punch before
    the previous one completes (while a fist is still in extending/
    retracting state). The penalty grows with consecutive violations.
    """

    def __init__(self, patience: int = 3):
        self._punches_while_busy = 0
        self._patience = patience

    def check(self, obs: np.ndarray, info: dict) -> float:
        """Return a negative reward if the agent is spamming punches.

        Detects spam by checking: did the agent land a hit while already
        having a fist in extending/retracting state? That means they
        threw a second punch before the first completed.

        Also checks if both fists are active simultaneously (extending
        or retracting both at once = spam pattern).
        """
        penalty = 0.0

        # Both fists active at once = spam (real boxers don't double-punch)
        left_active = float(obs[20])   # self_left_active
        right_active = float(obs[23])  # self_right_active
        left_state = float(obs[19])    # 0.25=extending, 0.5=retracting
        right_state = float(obs[22])

        left_busy = left_active and (left_state == 0.25 or left_state == 0.5)
        right_busy = right_active and (right_state == 0.25 or right_state == 0.5)

        if left_busy and right_busy:
            self._punches_while_busy += 1
            # Escalating penalty: first offense -0.02, second -0.04, etc.
            penalty -= 0.02 * min(self._punches_while_busy, 5)
        else:
            # Reset when agent shows patience
            if self._punches_while_busy > 0:
                self._punches_while_busy = max(0, self._punches_while_busy - 1)

        return penalty

    def reset(self):
        self._punches_while_busy = 0


# ── Phase 1 Reward ─────────────────────────────────────────────────

def make_reward(fighter_index: int = 0):
    """Return a reward function for Phase 1 tactical foundation training.

    Reward design — prioritized by importance:

    MOVEMENT & POSITIONING (learn to box, not button-mash):
        facing_opponent      +0.02  per step  (MUST face opponent — the #1 skill)
        sweet_spot_bonus     +0.01  when at punch range (80-140 dist)
        too_close_penalty    -0.01  when body-overlapping (< 60 dist)
        ring_center_bonus    +0.005 when away from edge
        ring_edge_penalty    -0.03  when near edge (discourage ring-out)

    HIT QUALITY (reward precision, not volume):
        head_hit_bonus       +0.10  per head hit (precision = high reward)
        body_hit_bonus       +0.04  per body hit
        block_success        +0.06  per successful block (defense pays)
        counter_hit_bonus    +0.15  per counter-punch hit (timing = skill)
        punch_spam_penalty   -0.02  escalating  (don't button-mash)

    DAMAGE ECONOMY (boxing = hit without getting hit):
        damage_dealt         +0.04  per step
        damage_received      -0.04  per step  (equal weight = learn defense)
        stamina_wasted       -0.002 per step when stamina < 30%

    TERMINAL:
        win_by_ko            +10.0
        win_by_ring_out      +5.0
        timeout              -2.0   (no winner = poor fight)
        loss                 -10.0
    """
    spam_tracker = PunchCooldownTracker()

    def reward_fn(obs: np.ndarray, info: dict, terminated: bool) -> float:
        reward = 0.0

        # ── Anti-stall ────────────────────────────────────────────
        reward -= 0.001

        # ── 1. FACING THE OPPONENT (most important skill) ───────
        # obs[7] = cos(angleToOpponent): 1.0 = directly facing, -1 = facing away
        cos_facing = float(obs[7])
        if cos_facing > 0.7:
            # Good facing: strongly rewarded
            reward += 0.02 * cos_facing
        elif cos_facing < 0.0:
            # Facing away: heavily penalized
            reward -= 0.03

        # ── 2. DISTANCE MANAGEMENT (punch range = 80-140 units) ─
        # obs[5] = dist / (ringRadius * 2) → dist = obs[5] * 700
        dist = float(obs[5]) * 700.0

        if 80 < dist < 140:
            # Sweet spot: at punching range
            reward += 0.01
        elif dist < 60:
            # Too close: body overlap = bad, you'll get pushed
            reward -= 0.01
        elif dist > 180:
            # Too far: out of range = stalling
            reward -= 0.005

        # ── 3. RING POSITION (stay away from edge) ──────────────
        # obs[30] = ringDistance / ringRadius; higher = safer
        ring_safety = float(obs[30])
        if ring_safety < 0.2:
            # Dangerously close to edge
            reward -= 0.03
        elif ring_safety > 0.5:
            reward += 0.005

        # ── 4. HIT QUALITY ──────────────────────────────────────
        # Head hits = precision, high reward
        reward += info.get("head_hits", 0.0) * 0.10
        # Body hits = decent
        reward += info.get("body_hits", 0.0) * 0.04
        # Successful blocks = defense mastery
        reward += info.get("blocked", 0.0) * 0.06
        # Counter-punches = timing skill, highest per-hit reward
        reward += info.get("countered", 0.0) * 0.15

        # ── 5. PUNCH SPAM PENALTY ───────────────────────────────
        reward += spam_tracker.check(obs, info)

        # ── 6. DAMAGE ECONOMY ────────────────────────────────────
        reward += info.get("damage_dealt", 0.0) * 0.04
        reward -= info.get("damage_received", 0.0) * 0.04

        # Stamina management: wasting stamina is bad
        stamina_pct = float(obs[14])  # self_stamina (normalized)
        if stamina_pct < 0.3:
            reward -= 0.002

        # ── 7. TERMINAL REWARDS ──────────────────────────────────
        if terminated:
            winner = info.get("winner")
            reason = info.get("reason")
            if winner == fighter_index:
                if reason in ("head_ko", "body_ko"):
                    reward += 10.0
                elif reason == "ring_out":
                    reward += 5.0
                elif reason == "timeout":
                    reward -= 2.0
            else:
                if reason in ("head_ko", "body_ko"):
                    reward -= 10.0
                elif reason == "ring_out":
                    reward -= 10.0
                elif reason == "timeout":
                    reward -= 2.0

            # Reset spam tracker at episode end
            spam_tracker.reset()

        return reward

    # Attach tracker so external code can reset it
    reward_fn.spam_tracker = spam_tracker  # type: ignore[attr-defined]

    return reward_fn