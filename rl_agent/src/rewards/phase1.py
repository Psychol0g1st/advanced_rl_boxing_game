"""
Phase 1 — Dummy Training Reward Shaper

Teaches basic motor skills against a stationary target.
"""

from __future__ import annotations

import numpy as np


def make_reward(fighter_index: int = 0):
    """Return a reward function for Phase 1 dummy training.

    Reward design:
        damage_dealt          +0.05 per step
        head_hit_bonus        +0.03 per head hit
        step_penalty         -0.001 per step
        facing_opponent      +0.001 * cos(angle_to_opponent)
        distance_to_opponent -0.0005 * distance (units)
        win_by_ko            +10.0  (terminal)
        timeout              -5.0  (terminal)
    """

    def reward_fn(obs: np.ndarray, info: dict, terminated: bool) -> float:
        reward = 0.0

        # Anti-stall
        reward -= 0.001

        # Damage dealt (step-level, from simulator internals)
        reward += info.get("damage_dealt", 0.0) * 0.05

        # Head hit bonus
        reward += info.get("head_hits", 0.0) * 0.03

        # Face the opponent: obs[7] == cos(angle_to_opponent), near 1 = facing
        reward += float(obs[7]) * 0.001

        # Encourage closing distance:
        #   obs[5] == dist / (ringRadius * 2)  → dist = obs[5] * 700
        dist = float(obs[5]) * 700.0
        reward -= 0.0005 * dist

        if terminated:
            winner = info.get("winner")
            reason = info.get("reason")
            if winner == fighter_index and reason in ("head_ko", "body_ko"):
                reward += 10.0
            elif reason == "timeout":
                reward -= 5.0

        return reward

    return reward_fn
