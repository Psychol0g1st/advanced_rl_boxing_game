"""
Phase 3 — Style-Specific Tactical Reward Shapers

Fine-tunes the self-play generalist into specialized fighting styles.
Each style applies different reward weights to shape behavior while
maintaining the tactical foundation (face opponent, don't spam, etc.)

Four fighting styles:

  Aggressive       — Pressure fighter: stay in range, combo, push to ropes.
                     Wins by KO.

  Defensive         — Out-fighter: lateral movement, blocks/counters,
                     controls ring center. Wins by ring-out.

  Counter-Puncher   — Bait & punish: guards at range, draws attacks,
                     devastates with counter-punches. Wins by counter-KO.

  Ring-Master        — Sumo/spatial controller: pushes opponent to edge,
                     uses body position. Wins by ring-out.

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
        center_bonus         +0.002 (stay safe while pressing)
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
        self_ring = float(obs[30])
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


# ── Counter-Puncher Style ───────────────────────────────────────────

def make_counter_puncher_reward(fighter_index: int = 0):
    """Return a reward function for the counter-puncher fighting style.

    Behavior: Bait & punish — guards at range, draws opponent attacks,
    then devastates with counter-punches (1.5× damage, 1.5× push).
    The matador of boxing: let them come, make them pay.

    Tactical emphasis:
        facing_opponent       +0.02  (must track to time counters)
        counter_hit           +0.25  (CORE IDENTITY — punish overcommits)
        block_success         +0.10  (guard absorbs attack = setup for counter)
        guard_while_opp_punch +0.005  (bait reward: guarding during attacks)
        bait_range (90-150)   +0.008  (sweet spot for baiting attacks)
        retreating_with_pursuit +0.003 (drawing them in)
        lateral_while_guarding +0.004 (circle and guard simultaneously)
        damage_received       -0.04  (some damage ok from bait, but not too much)
        head_hit              +0.08  (counter head hits are devastating)
        punch_spam            -0.025 escalating (discipline = timing)
    """
    spam_tracker = PunchCooldownTracker()

    def reward_fn(obs: np.ndarray, info: dict, terminated: bool) -> float:
        reward = 0.0

        # ── Anti-stall ──
        reward -= 0.001

        # ── FACING (critical for timing counters) ───────────────────
        cos_facing = float(obs[7])
        if cos_facing > 0.5:
            reward += 0.02 * cos_facing
        elif cos_facing < 0.0:
            reward -= 0.025  # Can't counter what you can't see

        # ── BAIT RANGE (edge of their reach = perfect bait distance) ─
        dist = float(obs[5]) * 700.0
        if 90 < dist < 150:
            reward += 0.008  # Sweet spot for drawing attacks
        elif dist < 70:
            reward -= 0.003  # Too close = not baiting, just brawling

        # ── GUARD WHILE OPPONENT PUNCHES (bait reward) ──────────────
        self_guarding = float(obs[35])  # selfGuarding
        opp_left_state = float(obs[25])  # opp_left_state (0.25=extending)
        opp_right_state = float(obs[28])  # opp_right_state
        opp_punching = opp_left_state == 0.25 or opp_right_state == 0.25

        if self_guarding > 0.5 and opp_punching and dist < 140:
            reward += 0.005  # Baiting: guarding while they attack = setup

        # ── LATERAL WHILE GUARDING (circle, draw, wait) ────────────
        lateral_vel = abs(float(obs[1]))
        if lateral_vel > 0.2 and self_guarding > 0.5 and dist < 160:
            reward += 0.004  # Circling behind guard = classic counter style

        # ── RETREATING WHILE OPPONENT PURSUES ──────────────────────
        # obs[0] = fwd_velocity; negative = moving backward
        fwd_vel = float(obs[0])
        # obs[10] = opponent's relative velocity toward us (forward component)
        opp_closing = float(obs[10])  # positive = opponent moving toward us
        if fwd_vel < -0.2 and opp_closing > 0.1:
            reward += 0.003  # Drawing opponent in

        # ── HIT QUALITY (counter-punching is the identity) ──────────
        reward += info.get("head_hits", 0.0) * 0.08
        reward += info.get("body_hits", 0.0) * 0.03
        reward += info.get("countered", 0.0) * 0.25   # CORE — punish overcommits
        reward += info.get("blocked", 0.0) * 0.10      # Guard = setup for counter

        # ── DAMAGE ECONOMY (moderate — absorb some from baiting) ────
        reward += info.get("damage_dealt", 0.0) * 0.03
        reward -= info.get("damage_received", 0.0) * 0.04

        # ── PUNCH SPAM (counter-punchers need discipline) ──────────
        reward += spam_tracker.check(obs, info)

        # ── RING SAFETY (stay centered to have room to maneuver) ────
        ring_safety = float(obs[30])
        if ring_safety > 0.5:
            reward += 0.003
        elif ring_safety < 0.2:
            reward -= 0.005  # Can't counter when cornered

        # ── STAMINA (counter-punchers must have stamina to explode) ──
        stamina_pct = float(obs[14])
        if stamina_pct < 0.3:
            reward -= 0.003  # Need stamina for counter bursts

        # ── TERMINAL ────────────────────────────────────────────────
        if terminated:
            winner = info.get("winner")
            reason = info.get("reason")
            if winner == fighter_index:
                if reason in ("head_ko", "body_ko"):
                    reward += 14.0   # Counter-KO = perfect execution
                elif reason == "ring_out":
                    reward += 7.0
                elif reason == "timeout":
                    reward += 4.0    # Attrition win is acceptable
            else:
                if reason in ("head_ko", "body_ko"):
                    reward -= 10.0
                elif reason == "ring_out":
                    reward -= 9.0    # Pushed out = worst for counter-puncher
                elif reason == "timeout":
                    reward -= 5.0
            spam_tracker.reset()

        return reward

    reward_fn.spam_tracker = spam_tracker  # type: ignore[attr-defined]
    return reward_fn


# ── Ring-Master Style ───────────────────────────────────────────────

def make_ring_master_reward(fighter_index: int = 0):
    """Return a reward function for the ring-master fighting style.

    Behavior: Sumo/spatial controller — uses body positioning, pushing,
    and ring awareness to drive opponents out. Punches are tools for
    pushing, not damage. Stays center, forces opponent to the edge.

    Tactical emphasis:
        center_position      +0.01  (control the center = control the fight)
        opponent_near_edge   +0.02  (they're almost out!)
        self_near_edge       -0.04  (never get cornered)
        close_distance       +0.008 (body contact for pushing)
        facing_opponent      +0.015 (must face to push)
        forward_motion_close +0.005 (pressing forward while in contact)
        body_hit             +0.02  (body hits push more)
        ring_out_win         +15.0  (THE victory condition)
        ring_out_loss        -12.0  (worst possible outcome)
        damage_received      -0.04  (can't push if KO'd)
        block_success        +0.04  (block then push)
    """
    spam_tracker = PunchCooldownTracker()

    def reward_fn(obs: np.ndarray, info: dict, terminated: bool) -> float:
        reward = 0.0

        # ── Anti-stall ──
        reward -= 0.001

        # ── FACING (must face opponent to push) ─────────────────────
        cos_facing = float(obs[7])
        if cos_facing > 0.6:
            reward += 0.015 * cos_facing
        elif cos_facing < 0.0:
            reward -= 0.025  # Can't push what you can't face

        # ── RING POSITION (the foundation of ring control) ──────────
        self_ring = float(obs[30])  # ringDistance / ringRadius

        # Reward staying near center
        if self_ring > 0.5:
            reward += 0.01 * self_ring  # Up to +0.01 at center
        elif self_ring < 0.2:
            reward -= 0.04  # Dangerously close to edge
        elif self_ring < 0.35:
            reward -= 0.01  # Getting too close

        # ── CLOSE DISTANCE (body contact = pushing position) ───────
        dist = float(obs[5]) * 700.0
        if dist < 70:
            reward += 0.008  # In pushing range
        elif dist < 100:
            reward += 0.004  # Closing in
        elif dist > 180:
            reward -= 0.005  # Too far to apply pressure

        # ── FORWARD MOTION WHILE CLOSE (pressing advantage) ────────
        fwd_vel = float(obs[0])  # positive = moving forward
        if fwd_vel > 0.3 and dist < 100:
            reward += 0.005  # Pressing forward in range

        # ── HIT QUALITY (body hits push, head hits are secondary) ──
        reward += info.get("body_hits", 0.0) * 0.02   # Body hits push more
        reward += info.get("head_hits", 0.0) * 0.01   # Head hits still useful
        reward += info.get("blocked", 0.0) * 0.04     # Block then push
        reward += info.get("countered", 0.0) * 0.03   # Counters create space

        # ── DAMAGE ECONOMY (need to survive to push) ───────────────
        reward += info.get("damage_dealt", 0.0) * 0.02   # Damage is secondary
        reward -= info.get("damage_received", 0.0) * 0.04  # Can't push if KO'd

        # ── PUNCH SPAM (ring-masters use positioning, not flurries) ─
        reward += spam_tracker.check(obs, info)

        # ── STAMINA (need stamina for sustained pushing) ────────────
        stamina_pct = float(obs[14])
        if stamina_pct < 0.25:
            reward -= 0.003

        # ── TERMINAL (ring-out is THE victory condition) ────────────
        if terminated:
            winner = info.get("winner")
            reason = info.get("reason")
            if winner == fighter_index:
                if reason == "ring_out":
                    reward += 15.0   # THE GOAL — perfect ring-out
                elif reason in ("head_ko", "body_ko"):
                    reward += 5.0    # KO is fine but not the specialty
                elif reason == "timeout":
                    reward += 2.0
            else:
                if reason == "ring_out":
                    reward -= 12.0   # Worst: pushed out yourself
                elif reason in ("head_ko", "body_ko"):
                    reward -= 8.0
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
    "counter_puncher": {
        "reward_fn": make_counter_puncher_reward,
        "learning_rate": 2e-4,
        "ent_coef": 0.01,
        "description": "Bait & punish — guards at range, draws attacks, devastates with 1.5× counter-punches",
    },
    "ring_master": {
        "reward_fn": make_ring_master_reward,
        "learning_rate": 3e-4,
        "ent_coef": 0.012,
        "description": "Sumo controller — pushes opponent to edge with body position, wins by ring-out",
    },
}

STYLE_NAMES = list(STYLES.keys())