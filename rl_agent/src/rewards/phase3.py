"""
Phase 3 — Style-Specific Tactical Reward Shapers

Fine-tunes the self-play generalist into specialized fighting styles.
Each style applies different reward weights to shape behavior while
maintaining the tactical foundation (face opponent, don't spam, etc.)

Observation indices — see phase1.py header for full reference.
Fist state values: 0=idle, 0.25=extending, 0.5=retracting,
                   0.75=guarding, 1.0=cooldown
"""

from __future__ import annotations

import numpy as np

from rewards.phase1 import PunchCooldownTracker


# ── Aggressive Style ────────────────────────────────────────────────

def make_aggressive_reward(fighter_index: int = 0):
    """Return a reward function for the aggressive fighting style.

    Behavior: Pressure fighter — stays in range, throws combinations,
    blocks occasionally, pushes opponent to the ropes/edge.
    Wins by KO.

    Tactical emphasis:
        facing_opponent      +0.015 (must face to attack)
        sweet_spot           +0.008 (stay in range to pressure)
        opponent_edge_bonus  +0.005 (push opponent to edge)
        head_hit             +0.10  (precision punching)
        counter_hit          +0.12  (counter while advancing)
        block_success        +0.04  (occasional defense)
        damage_dealt         +0.06  (volume + damage)
        damage_received      -0.02  (trading hits is OK)
        punch_spam           -0.02  escalating (even aggressors need timing)
    """
    spam_tracker = PunchCooldownTracker()

    def reward_fn(obs: np.ndarray, info: dict, terminated: bool) -> float:
        reward = 0.0

        # ── Anti-stall ──
        reward -= 0.001

        # ── FACING (attack requires facing) ──────────────────────────
        cos_facing = float(obs[7])
        if cos_facing > 0.7:
            reward += 0.015 * cos_facing
        elif cos_facing < 0.0:
            reward -= 0.02

        # ── RANGE (stay in punching range) ───────────────────────────
        dist = float(obs[5]) * 700.0
        if 60 < dist < 140:
            reward += 0.008
        elif dist < 50:
            reward -= 0.005  # Too close even for aggressive

        # ── PUSH OPPONENT TO EDGE ────────────────────────────────────
        # obs[30] = opponent ringDistance? No — it's SELF ringDistance.
        # We don't have direct opponent ring distance, but we can approximate:
        # If we're at center and opponent is nearby, opponent might be near edge.
        # Use dist + self ring distance to estimate opponent ring safety.
        self_ring = float(obs[30])
        # If we're safe and opponent is at distance, they might be near edge
        # This is crude but encourages pushing behavior via winning ring-outs
        if self_ring > 0.5:
            reward += 0.002  # Bonus for staying center while pressing

        # ── HIT QUALITY ──────────────────────────────────────────────
        reward += info.get("head_hits", 0.0) * 0.10
        reward += info.get("body_hits", 0.0) * 0.05
        reward += info.get("countered", 0.0) * 0.12
        reward += info.get("blocked", 0.0) * 0.04

        # ── DAMAGE ECONOMY (skewed toward dealing) ───────────────────
        reward += info.get("damage_dealt", 0.0) * 0.06
        reward -= info.get("damage_received", 0.0) * 0.02

        # ── PUNCH SPAM (even aggressors need combos, not spam) ───────
        reward += spam_tracker.check(obs, info)

        # ── STAMINA (aggressive uses lots, monitor it) ──────────────
        stamina_pct = float(obs[14])
        if stamina_pct < 0.2:
            reward -= 0.003  # Exhausted = vulnerable

        # ── TERMINAL ────────────────────────────────────────────────
        if terminated:
            winner = info.get("winner")
            reason = info.get("reason")
            if winner == fighter_index:
                if reason in ("head_ko", "body_ko"):
                    reward += 15.0   # KO is the goal
                elif reason == "ring_out":
                    reward += 8.0    # Push-out is fine
                elif reason == "timeout":
                    reward += 3.0
            else:
                if reason in ("head_ko", "body_ko"):
                    reward -= 10.0
                elif reason == "ring_out":
                    reward -= 8.0
                elif reason == "timeout":
                    reward -= 5.0
            spam_tracker.reset()

        return reward

    reward_fn.spam_tracker = spam_tracker  # type: ignore[attr-defined]
    return reward_fn


# ── Defensive Style ─────────────────────────────────────────────────

def make_defensive_reward(fighter_index: int = 0):
    """Return a reward function for the defensive fighting style.

    Behavior: Out-fighter — uses lateral movement, blocks/counters,
    controls ring center, wins by ring-out or attrition.
    Lets the opponent overcommit, then punishes mistakes.

    Tactical emphasis:
        facing_opponent      +0.015 (track the threat)
        ring_center_bonus    +0.008 (control center = control fight)
        ring_edge_penalty    -0.01  (stay away from edge)
        lateral_movement     +0.003 when strafing (obs[1] != 0)
        head_hit             +0.08  (counter-punch precision)
        counter_hit          +0.20  (highest reward — punish overcommit)
        block_success        +0.10  (blocking is primary defense)
        damage_received      -0.08  (avoid getting hit)
        damage_dealt         +0.02  (opportunistic offense)
        punch_spam           -0.03  escalating (defense needs patience)
    """
    spam_tracker = PunchCooldownTracker()

    def reward_fn(obs: np.ndarray, info: dict, terminated: bool) -> float:
        reward = 0.0

        # ── Anti-stall ──
        reward -= 0.001

        # ── FACING (keep eyes on opponent) ──────────────────────────
        cos_facing = float(obs[7])
        if cos_facing > 0.7:
            reward += 0.015 * cos_facing
        elif cos_facing < 0.0:
            reward -= 0.02

        # ── RING CENTER (the defensive foundation) ─────────────────
        ring_safety = float(obs[30])
        if ring_safety > 0.5:
            reward += 0.008 * ring_safety
        elif ring_safety < 0.2:
            reward -= 0.01

        # ── LATERAL MOVEMENT (strafe/slide = defensive footwork) ──
        # obs[1] = right_velocity / maxSpeed  → lateral movement
        lateral_vel = abs(float(obs[1]))
        dist = float(obs[5]) * 700.0
        if lateral_vel > 0.3 and dist < 160:
            # Moving laterally while in range = good defensive footwork
            reward += 0.003

        # ── RANGE (prefer mid-long range) ───────────────────────────
        if dist > 80 and dist < 160:
            reward += 0.003  # Comfortable defensive range
        elif dist < 60:
            reward -= 0.005  # Too close for a defensive fighter

        # ── HIT QUALITY (counter-punching is the defensive weapon) ─
        reward += info.get("head_hits", 0.0) * 0.08
        reward += info.get("body_hits", 0.0) * 0.03
        reward += info.get("countered", 0.0) * 0.20   # highest single reward
        reward += info.get("blocked", 0.0) * 0.10

        # ── DAMAGE ECONOMY (skewed toward avoiding) ────────────────
        reward -= info.get("damage_received", 0.0) * 0.08
        reward += info.get("damage_dealt", 0.0) * 0.02

        # ── PUNCH SPAM (defensive style needs patience) ────────────
        reward += spam_tracker.check(obs, info)

        # ── STAMINA (defensive style manages stamina carefully) ────
        stamina_pct = float(obs[14])
        if stamina_pct < 0.3:
            reward -= 0.002

        # ── TERMINAL ────────────────────────────────────────────────
        if terminated:
            winner = info.get("winner")
            reason = info.get("reason")
            if winner == fighter_index:
                if reason == "ring_out":
                    reward += 15.0   # Ring-out is the goal
                elif reason in ("head_ko", "body_ko"):
                    reward += 8.0
                elif reason == "timeout":
                    reward += 5.0
            else:
                if reason in ("head_ko", "body_ko"):
                    reward -= 10.0
                elif reason == "ring_out":
                    reward -= 10.0
                elif reason == "timeout":
                    reward -= 5.0
            spam_tracker.reset()

        return reward

    reward_fn.spam_tracker = spam_tracker  # type: ignore[attr-defined]
    return reward_fn


# ── Style Registry ─────────────────────────────────────────────────

STYLES = {
    "aggressive": {
        "reward_fn": make_aggressive_reward,
        "learning_rate": 5e-4,
        "ent_coef": 0.015,
        "description": "Pressure fighter — stays in range, combos, blocks occasionally, wins by KO",
    },
    "defensive": {
        "reward_fn": make_defensive_reward,
        "learning_rate": 2e-4,
        "ent_coef": 0.008,
        "description": "Out-fighter — lateral movement, blocks/counters, controls center, wins by ring-out",
    },
}

STYLE_NAMES = list(STYLES.keys())