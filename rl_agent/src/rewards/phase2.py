"""
Phase 2 — Self-Play Tactical Reward Shaper

Sparse terminal bonuses with LIGHT tactical shaping during self-play.
Heavily shaped rewards distort self-play Nash equilibrium, but 
completely sparse rewards take forever to discover basic boxing.

This uses "micro-shaping" — tiny per-step nudges that point the agent
in the right direction without overwhelming the terminal signal.

Observation indices — see phase1.py header for full reference.
"""

from __future__ import annotations

import numpy as np


# ── Phase 2 Reward ─────────────────────────────────────────────────

def make_reward(fighter_index: int = 0):
    """Return a reward function for Phase 2 self-play training.

    Reward design — terminal-dominant with micro-shaping:

    TERMINAL (dominant signal):
        win_by_ko            +10.0  (preferred — proves fighting skill)
        win_by_ring_out        +8.0  (valid but less skill than KO)
        win_by_timeout        +3.0  (marginal win — didn't finish)
        loss_by_ko           -10.0
        loss_by_ring_out      -8.0
        loss_by_timeout      -10.0  (loss is loss)

    MICRO-SHAPING (tiny per-step nudges, not dominant):
        facing_opponent      +0.003 per step (face your opponent)
        sweet_spot            +0.002 when at punch range
        ring_edge_penalty    -0.005 when near edge
        head_hit              +0.02  per head hit
        counter_hit           +0.03  per counter (timing skill)

    ANTI-STALL:
        step_penalty         -0.001 per step
    """

    def reward_fn(obs: np.ndarray, info: dict, terminated: bool) -> float:
        reward = 0.0

        # ── Anti-stall ────────────────────────────────────────────
        reward -= 0.001

        # ── Micro-shaping: face opponent ─────────────────────────
        cos_facing = float(obs[7])
        if cos_facing > 0.5:
            reward += 0.003 * cos_facing

        # ── Micro-shaping: punch range ────────────────────────────
        dist = float(obs[5]) * 700.0
        if 80 < dist < 140:
            reward += 0.002

        # ── Micro-shaping: ring safety ────────────────────────────
        ring_safety = float(obs[30])
        if ring_safety < 0.15:
            reward -= 0.005

        # ── Micro-shaping: hit quality ─────────────────────────────
        reward += info.get("head_hits", 0.0) * 0.02
        reward += info.get("countered", 0.0) * 0.03

        # ── TERMINAL ──────────────────────────────────────────────
        if terminated:
            winner = info.get("winner")
            reason = info.get("reason")
            if winner == fighter_index:
                if reason in ("head_ko", "body_ko"):
                    reward += 10.0
                elif reason == "ring_out":
                    reward += 8.0
                elif reason == "timeout":
                    reward += 3.0
            else:
                if reason in ("head_ko", "body_ko"):
                    reward -= 10.0
                elif reason == "ring_out":
                    reward -= 8.0
                elif reason == "timeout":
                    reward -= 10.0

        return reward

    return reward_fn