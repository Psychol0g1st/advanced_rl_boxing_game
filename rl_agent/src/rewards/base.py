"""
Base reward function for the boxing environment.

The reward is computed from the environment's step info (damage, ring position, etc.)
and can be customized via weight parameters to produce different fighting styles.
"""

from __future__ import annotations

import numpy as np


def compute_reward(
    obs: np.ndarray,
    info: dict,
    weights: dict | None = None,
) -> float:
    """Compute shaped reward for one step.

    Observation layout (35-dim):
        0:  self velocity forward / maxSpeed
        1:  self velocity right / maxSpeed
        2:  self angular velocity / maxAngularSpeed
        3:  rel opponent position dot forward / ringRadius
        4:  rel opponent position dot right / ringRadius
        5:  distance to opponent / (ringRadius * 2)
        6:  sin(angle to opponent)
        7:  cos(angle to opponent)
        8:  sin(relative facing)
        9:  cos(relative facing)
        10: rel velocity dot forward / maxSpeed
        11: rel velocity dot right / maxSpeed
        12: self head current / head max
        13: self body current / body max
        14: self stamina / stamina max
        15: opponent head current / head max
        16: opponent body current / body max
        17: opponent stamina / stamina max
        18-29: fist states (progress, state, active ×4)
        30: ring distance / ringRadius (0=center, 1=edge)
        31: self stunned ticks / max
        32: opponent stunned ticks / max
        33: tick / maxTicks
        34: done flag

    Args:
        obs: 35-dim observation vector (from self perspective).
        info: Step info dict with keys like 'damage_dealt', 'damage_received',
              'winner', 'reason', 'head_hits', 'body_hits'.
        weights: Dict of reward weight multipliers. Keys:
            - damage_dealt (default: 0.03)
            - damage_received (default: -0.02)
            - head_hit_bonus (default: 0.02)
            - ring_center (default: 0.001)
            - facing_opponent (default: 0.0005)
            - step_penalty (default: -0.0005)
            - win_bonus (default: 10.0)
            - loss_penalty (default: -10.0)
            - counter_bonus (default: 0.0)  -- requires step_info.is_counter

    Returns:
        Total shaped reward for this step.
    """
    w = {
        "damage_dealt": 0.03,
        "damage_received": -0.02,
        "head_hit_bonus": 0.02,
        "ring_center": 0.001,
        "facing_opponent": 0.0005,
        "step_penalty": -0.0005,
        "win_bonus": 10.0,
        "loss_penalty": -10.0,
        "counter_bonus": 0.0,
    }
    if weights:
        w.update(weights)

    reward = 0.0

    # ── Anti-stall: small penalty every step ────────────────────────
    reward += w["step_penalty"]

    # ── Ring control: prefer center ─────────────────────────────────
    ring_dist = obs[30]  # 0 = center, 1 = edge
    reward += w["ring_center"] * (1.0 - ring_dist)  # positive for center

    # ── Facing opponent ─────────────────────────────────────────────
    facing_score = obs[7]  # cos(angleToOpponent), 1 = facing directly
    reward += w["facing_opponent"] * max(0.0, float(facing_score))

    # ── Damage rewards ──────────────────────────────────────────────
    damage_dealt = info.get("damage_dealt", 0.0)
    damage_received = info.get("damage_received", 0.0)
    head_hits = info.get("head_hits", 0)

    reward += w["damage_dealt"] * float(damage_dealt)
    reward += w["damage_received"] * float(damage_received)
    reward += w["head_hit_bonus"] * float(head_hits)

    # ── Counter-hit bonus ──────────────────────────────────────────
    step_info = info.get("step_info", {})
    if step_info.get("is_counter") and w["counter_bonus"] != 0:
        reward += w["counter_bonus"] * float(damage_dealt)

    # ── Terminal rewards ───────────────────────────────────────────
    winner = info.get("winner")
    # Note: terminal rewards are applied ONCE at the terminal step
    # This is done externally in the training loop, not here.
    # We include them as a hook for when this function is used directly.

    return reward


# ── Pre-set style weight configurations ──────────────────────────────

BASE_WEIGHTS = {
    "damage_dealt": 0.03,
    "damage_received": -0.02,
    "head_hit_bonus": 0.02,
    "ring_center": 0.001,
    "facing_opponent": 0.0005,
    "step_penalty": -0.0005,
    "win_bonus": 10.0,
    "loss_penalty": -10.0,
    "counter_bonus": 0.0,
}

AGGRESSIVE_WEIGHTS = {
    **BASE_WEIGHTS,
    "damage_dealt": 0.15,       # 5× damage reward — overwhelm with offense
    "damage_received": -0.005,  # Quarter penalty — barely cares about trading
    "head_hit_bonus": 0.08,     # 4× head hit bonus
    "ring_center": 0.0002,      # Minimal — doesn't care about ring position
    "facing_opponent": 0.004,   # 8× facing — face-hug opponent
    "step_penalty": -0.001,     # Double penalty — push for fast KOs
}

COUNTER_WEIGHTS = {
    **BASE_WEIGHTS,
    "damage_dealt": 0.04,       # Slightly above base — reward landing hits
    "damage_received": -0.01,   # Low penalty — don't retreat, stay in range
    "counter_bonus": 0.25,      # Huge counter reward — main driver
    "head_hit_bonus": 0.03,     # Reward head precision
    "ring_center": 0.003,       # 3× — avoid ring-out
    "facing_opponent": 0.003,   # 10× — stay engaged, face opponent
    "step_penalty": -0.0003,    # Less penalty — allow patience
}

DEFENSIVE_WEIGHTS = {
    **BASE_WEIGHTS,
    "damage_dealt": 0.02,
    "damage_received": -0.06,   # 3× penalty (strongly avoid damage)
    "ring_center": 0.003,       # 3× center preference
    "head_hit_bonus": 0.01,
    "facing_opponent": 0.0003,
}

BALANCED_WEIGHTS = {
    **BASE_WEIGHTS,
}

STYLE_WEIGHTS = {
    "base": BASE_WEIGHTS,
    "aggressive": AGGRESSIVE_WEIGHTS,
    "counter": COUNTER_WEIGHTS,
    "defensive": DEFENSIVE_WEIGHTS,
    "balanced": BALANCED_WEIGHTS,
}
