"""
Opponent Pool — Self-Play Pool Management + ELO Tracking

Manages a pool of opponent policies for self-play training:
  - Stores named checkpoints with their policy callables
  - Samples opponents according to configurable probability weights
  - Tracks ELO ratings for every pool member
  - Saves/loads ELO history as JSON

Architecture per TRAINING_PLAN.md §4.2:
  Opponent               Probability    Purpose
  ─────────────────────   ───────────    ─────────────────────────────
  Current policy         50%            Learn to beat itself (Nash eq)
  Past snapshot 100K     20%            Prevent forgetting
  Past snapshot 200K     15%            Maintain diversity
  Phase 1 dummy_v1       10%            Baseline anchor
  Random uniform         5%             Exploration, prevent collapse
"""

from __future__ import annotations

import json
import logging
import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

logger = logging.getLogger(__name__)

# ELO configuration
ELO_K = 32.0  # K-factor (sensitivity to individual match results)
ELO_INITIAL = 1000.0


@dataclass
class PoolEntry:
    """A single opponent entry in the pool."""
    name: str
    policy: Callable[[np.ndarray], int] | None  # None = special (random/idle)
    elo: float = ELO_INITIAL
    timesteps: int = 0  # When this checkpoint was saved (0 = not a checkpoint)
    is_current: bool = False  # Is this the currently training policy?


@dataclass
class OpponentSample:
    """Result of sampling from the pool."""
    name: str
    policy: Callable[[np.ndarray], int]


class OpponentPool:
    """Manages opponent diversity and ELO tracking for self-play training."""

    def __init__(
        self,
        snapshot_interval: int = 100_000,
        weights: dict[str, float] | None = None,
    ):
        """
        Args:
            snapshot_interval: Timesteps between adding past snapshots to pool.
            weights: Override default sampling probabilities per category.
        """
        self.entries: list[PoolEntry] = []
        self.snapshot_interval = snapshot_interval
        self.weights = weights or {
            "current": 0.50,
            "past_100k": 0.20,
            "past_200k": 0.15,
            "phase1": 0.10,
            "random": 0.05,
        }
        self._elo_history: list[dict] = []
        self._last_snapshot_timesteps = 0

    # ── Pool Management ────────────────────────────────────────────

    def add(
        self,
        name: str,
        policy: Callable[[np.ndarray], int] | None = None,
        timesteps: int = 0,
        is_current: bool = False,
    ) -> None:
        """Add a policy to the pool."""
        entry = PoolEntry(
            name=name,
            policy=policy,
            timesteps=timesteps,
            is_current=is_current,
        )
        self.entries.append(entry)
        logger.info("Pool: added %s (timesteps=%d, is_current=%s)", name, timesteps, is_current)

    def update_current(self, policy: Callable[[np.ndarray], int]) -> None:
        """Update the current-policy entry (called after each PPO update)."""
        for entry in self.entries:
            if entry.is_current:
                entry.policy = policy
                return
        # If no current entry exists, create one
        self.add("current", policy, is_current=True)

    def maybe_add_snapshot(
        self,
        timesteps: int,
        save_fn: Callable[[str], None] | None = None,
    ) -> str | None:
        """Add a past snapshot if enough timesteps have elapsed.

        Args:
            timesteps: Current total training timesteps.
            save_fn: Optional callback to save the checkpoint before adding.

        Returns:
            Name of the added snapshot, or None if not added.
        """
        if timesteps - self._last_snapshot_timesteps < self.snapshot_interval:
            return None

        self._last_snapshot_timesteps = timesteps
        name = f"snapshot_{timesteps // 1000}k"
        logger.info("Pool: adding snapshot %s at timesteps=%d", name, timesteps)
        return name

    def remove_old_snapshots(self, keep: int = 5) -> None:
        """Remove oldest snapshot entries, keeping only the most recent `keep`."""
        snapshots = [(i, e) for i, e in enumerate(self.entries)
                     if e.name.startswith("snapshot_")]
        if len(snapshots) <= keep:
            return
        # Sort by timestep descending, remove oldest
        snapshots.sort(key=lambda x: x[1].timesteps, reverse=True)
        to_remove = [idx for idx, _ in snapshots[keep:]]
        for idx in sorted(to_remove, reverse=True):
            removed = self.entries.pop(idx)
            logger.info("Pool: removed old snapshot %s", removed.name)

    # ── Sampling ───────────────────────────────────────────────────

    def sample(self) -> OpponentSample:
        """Sample an opponent from the pool according to probability weights.

        Categories:
          - current: the currently training policy
          - past_100k: snapshots within last 100K steps
          - past_200k: snapshots within last 200K steps
          - phase1: Phase 1 dummy checkpoint
          - random: uniform random actions
        """
        w = self.weights

        # Normalize weights
        total = sum(w.values())
        if total <= 0:
            raise ValueError("All sampling weights are zero")

        # Draw category
        r = np.random.random() * total
        cumulative = 0.0
        category = "random"

        for cat, weight in w.items():
            cumulative += weight
            if r <= cumulative:
                category = cat
                break

        # Resolve category to a specific entry
        if category == "current":
            current_entries = [e for e in self.entries if e.is_current and e.policy is not None]
            if current_entries:
                entry = current_entries[0]
                return OpponentSample(name=entry.name, policy=entry.policy)

        elif category == "past_100k":
            # Snapshots within last 100K steps
            past = [e for e in self.entries
                    if e.name.startswith("snapshot_") and e.policy is not None
                    and e.timesteps >= (self._last_snapshot_timesteps - 100_000)]
            if past:
                entry = past[np.random.randint(len(past))]
                return OpponentSample(name=entry.name, policy=entry.policy)

        elif category == "past_200k":
            past = [e for e in self.entries
                    if e.name.startswith("snapshot_") and e.policy is not None
                    and e.timesteps >= (self._last_snapshot_timesteps - 200_000)]
            if past:
                entry = past[np.random.randint(len(past))]
                return OpponentSample(name=entry.name, policy=entry.policy)

        elif category == "phase1":
            phase1 = [e for e in self.entries
                      if e.name in ("dummy_v1", "phase1") and e.policy is not None]
            if phase1:
                entry = phase1[0]
                return OpponentSample(name=entry.name, policy=entry.policy)

        # Fallback: random or any available entry
        if category == "random" or True:
            return OpponentSample(
                name="random",
                policy=lambda obs: int(np.random.randint(0, 13)),
            )

    # ── ELO Tracking ───────────────────────────────────────────────

    def expected_score(self, rating_a: float, rating_b: float) -> float:
        """Expected score for player A vs player B."""
        return 1.0 / (1.0 + 10.0 ** ((rating_b - rating_a) / 400.0))

    def update_elo(
        self,
        name_a: str,
        name_b: str,
        score_a: float,  # 1.0 = win, 0.0 = loss, 0.5 = draw
    ) -> None:
        """Update ELO ratings after a match.

        Args:
            name_a: Entry name for player A (winner side).
            name_b: Entry name for player B.
            score_a: 1.0 if A won, 0.0 if B won, 0.5 for draw/timeout.
        """
        entry_a = self._find_entry(name_a)
        entry_b = self._find_entry(name_b)
        if entry_a is None or entry_b is None:
            return

        expected_a = self.expected_score(entry_a.elo, entry_b.elo)
        expected_b = 1.0 - expected_a

        entry_a.elo += ELO_K * (score_a - expected_a)
        entry_b.elo += ELO_K * ((1.0 - score_a) - expected_b)

    def _find_entry(self, name: str) -> PoolEntry | None:
        for e in self.entries:
            if e.name == name:
                return e
        return None

    def record_elo_snapshot(self, timesteps: int) -> dict:
        """Record current ELO ratings and append to history."""
        snapshot = {
            "timesteps": timesteps,
            "ratings": {e.name: round(e.elo, 1) for e in self.entries},
        }
        self._elo_history.append(snapshot)
        return snapshot

    def save_elo_history(self, path: str | Path) -> None:
        """Save full ELO history to JSON."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(self._elo_history, f, indent=2)
        logger.info("ELO history saved to %s (%d snapshots)", path, len(self._elo_history))

    def load_elo_history(self, path: str | Path) -> None:
        """Load ELO history from JSON."""
        path = Path(path)
        if not path.exists():
            return
        with open(path) as f:
            self._elo_history = json.load(f)
        logger.info("ELO history loaded from %s (%d snapshots)", path, len(self._elo_history))

    # ── Tournament ─────────────────────────────────────────────────

    def run_tournament(
        self,
        n_matches: int = 10,
        env_factory: Callable[[], Any] | None = None,
        max_steps: int = 3600,
    ) -> dict[str, dict[str, float]]:
        """Run a round-robin tournament between all pool entries with policies.

        Returns a dict of win rates: {entry_name: {opponent_name: win_rate}}
        """
        competitors = [e for e in self.entries if e.policy is not None]
        results: dict[str, dict[str, list[int]]] = {}

        for a in competitors:
            results[a.name] = {}
            for b in competitors:
                if a.name == b.name:
                    continue
                wins = 0
                for _ in range(n_matches):
                    # This is a simplified stub — the actual tournament
                    # requires running episodes in BoxingEnv
                    # For now, we track structure only
                    pass
                results[a.name][b.name] = []

        # Real tournaments will be run in the training script
        return {}

    def get_standings(self) -> list[dict]:
        """Get current ELO standings, sorted by rating descending."""
        return sorted(
            [{"name": e.name, "elo": round(e.elo, 1), "timesteps": e.timesteps}
             for e in self.entries],
            key=lambda x: x["elo"],
            reverse=True,
        )

    def __len__(self) -> int:
        return len(self.entries)

    def __repr__(self) -> str:
        standings = self.get_standings()
        entries_str = "\n  ".join(
            f"{s['name']}: ELO={s['elo']}" for s in standings
        )
        return f"OpponentPool({len(self)} entries):\n  {entries_str}"