"""
BoxingEnv — Gymnasium environment wrapping the TypeScript FightEnv simulator.

The TypeScript `FightEnv` runs as a subprocess communicating via JSONL (one JSON
object per line on stdin/stdout). This wrapper spawns the process and translates
the protocol into standard Gymnasium `reset()` / `step()` calls.

Usage:
    env = BoxingEnv(fighter_index=0, opponent_policy="idle")
    obs, info = env.reset()
    obs, reward, terminated, truncated, info = env.step(action)
"""

from __future__ import annotations

import json
import subprocess
import os
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np
import gymnasium as gym


# ── Path to the TypeScript simulator entry point ──────────────────────
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_SIM_DIR = _PROJECT_ROOT.parent / "simulation"
_SIM_SCRIPT = _SIM_DIR / "src" / "lib" / "server" / "rl_simulator.ts"


def _find_sim_command(ws_port: int = 0) -> tuple[list[str], str]:
    """Resolve how to invoke the TypeScript simulator.

    Uses `pnpm rl:headless` from the simulation directory.
    When ``ws_port > 0``, the simulator also opens a WebSocket server
    for real-time visualization of the training process.

    Returns:
        (command_list, cwd) — command to execute and working directory.
    """
    if _SIM_DIR.exists():
        cmd = ["pnpm", "rl:headless", "--", "--stdio"]
        if ws_port > 0:
            cmd.append(f"--ws-port={ws_port}")
        return cmd, str(_SIM_DIR)
    raise RuntimeError(
        f"Simulation directory not found at {_SIM_DIR}. "
        "Ensure the simulation package exists."
    )


class BoxingEnv(gym.Env):
    """Gymnasium environment for the 2D boxing arena.

    Each instance controls ONE fighter (index 0 = blue, index 1 = red).
    The opponent is controlled by a policy specified at construction time.

    Observation space: Box(37,) — normalized ego-centric features in [-1, 1]
    Action space: Discrete(14) — see Action enum in types.ts
    """

    # ── Class-level process pool for sharing subprocesses ────────────
    _shared_process: subprocess.Popen | None = None
    _shared_counter: int = 0
    _shared_lock: Any = None  # threading.Lock, set on first use
    _shared_ws_port: int = 0  # ws_port used by the shared process

    def __init__(
        self,
        fighter_index: int = 0,
        opponent_policy: str | Callable[[np.ndarray], int] = "idle",
        seed: int | None = None,
        record: bool = False,
        shared_process: bool = True,
        opponent_health_mult: float = 1.0,
        reward_fn: Callable[[np.ndarray, dict, bool], float] | None = None,
        ws_port: int = 0,
    ):
        """
        Args:
            fighter_index: 0 (blue) or 1 (red) — which fighter this env controls.
            opponent_policy: "scripted", "random", "idle", or a callable
                `fn(opponent_obs: np.ndarray) -> int`.
            seed: RNG seed for reproducible episodes.
            record: If True, record the full fight state history (for snapshots).
            shared_process: If True, share one TS process across env instances.
            opponent_health_mult: Multiplier for opponent head/body health (1.0 = normal, 2.0 = double).
            reward_fn: Optional callback `(obs, info, terminated) -> float` that
                overrides the simulator's built-in reward.
            ws_port: If > 0, the TS simulator opens a WebSocket server on this
                port for real-time fight visualization. Ignored when shared_process=True
                (the first env instance's ws_port wins).
        """
        super().__init__()

        self.fighter_index = fighter_index
        self.opponent_fighter_index = 1 - fighter_index
        self.opponent_policy = opponent_policy
        self.record = record
        self.shared_process = shared_process
        self._seed = seed or int(time.time() * 1000) % (2**31)
        self.opponent_health_mult = opponent_health_mult
        self.reward_fn = reward_fn

        # Cached observations for callable opponent policies
        self._cached_opponent_obs: np.ndarray | None = None
        self._last_obs: np.ndarray | None = None

        # Gym spaces
        self.action_space = gym.spaces.Discrete(14)
        self.observation_space = gym.spaces.Box(
            low=-1.0, high=1.0, shape=(37,), dtype=np.float32
        )

        # Internal
        self._process: subprocess.Popen | None = None
        self._recording: list[dict] = []
        self.ws_port = ws_port
        self._tick: int = 0

    # ── Process management ──────────────────────────────────────────

    @classmethod
    def _get_shared_process(cls, ws_port: int = 0) -> subprocess.Popen:
        """Get or create a shared simulator process."""
        if cls._shared_lock is None:
            import threading
            cls._shared_lock = threading.Lock()

        with cls._shared_lock:
            if cls._shared_process is None or cls._shared_process.poll() is not None:
                cls._shared_ws_port = ws_port
                cmd, cwd = _find_sim_command(ws_port=ws_port)
                cls._shared_process = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    bufsize=1,
                    cwd=cwd,
                )
                # Read hello message (skip pnpm noise, find the first JSON line)
                for _ in range(20):  # Try up to 20 lines
                    line = cls._shared_process.stdout.readline()
                    if not line:
                        raise RuntimeError("Simulator process closed before hello")
                    line = line.strip()
                    if line and line.startswith("{"):
                        _ = json.loads(line)
                        break
                else:
                    raise RuntimeError("Could not find hello JSON from simulator")

            cls._shared_counter += 1
            return cls._shared_process

    @classmethod
    def _release_shared_process(cls):
        """Decrement shared counter; kill process when no more users."""
        if cls._shared_lock is None:
            return
        with cls._shared_lock:
            cls._shared_counter -= 1
            if cls._shared_counter <= 0 and cls._shared_process is not None:
                try:
                    cls._shared_process.stdin.write(json.dumps({"cmd": "close"}) + "\n")
                    cls._shared_process.stdin.flush()
                    cls._shared_process.wait(timeout=3)
                except Exception:
                    cls._shared_process.kill()
                cls._shared_process = None
                cls._shared_counter = 0

    def _ensure_process(self) -> subprocess.Popen:
        """Get the process for this environment instance."""
        if self.shared_process:
            return self._get_shared_process(ws_port=self.ws_port)
        if self._process is None or self._process.poll() is not None:
            cmd, cwd = _find_sim_command(ws_port=self.ws_port)
            self._process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
                cwd=cwd,
            )
            # Read hello message (skip pnpm noise, find the first JSON line)
            for _ in range(20):
                line = self._process.stdout.readline()
                if not line:
                    raise RuntimeError("Simulator process closed before hello")
                line = line.strip()
                if line and line.startswith("{"):
                    _ = json.loads(line)
                    break
            else:
                raise RuntimeError("Could not find hello JSON from simulator")
        return self._process

    def _send_cmd(self, cmd: dict) -> dict:
        """Send a JSON command and read the JSON response.

        Skips blank or non-JSON lines (pnpm startup noise, blank lines)
        before finding the actual JSON response.
        """
        proc = self._ensure_process()
        proc.stdin.write(json.dumps(cmd) + "\n")
        proc.stdin.flush()
        for _ in range(50):  # skip up to 50 noise lines
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError("Simulator process closed unexpectedly")
            line = line.strip()
            if line and line.startswith("{"):
                return json.loads(line)
        raise RuntimeError("Could not find JSON response from simulator")

    # ── Gym API ─────────────────────────────────────────────────────

    def reset(
        self, seed: int | None = None, options: dict | None = None
    ) -> tuple[np.ndarray, dict]:
        """Reset the environment to a new episode.

        Returns:
            observation: 37-dim float32 array in [-1, 1]
            info: dict with extra information
        """
        if seed is not None:
            self._seed = seed

        # If opponent_policy supports dynamic sampling, do it now
        if hasattr(self.opponent_policy, "sample"):
            self.opponent_policy.sample()  # type: ignore[union-attr]

        result = self._send_cmd({
            "cmd": "reset",
            "seed": self._seed,
            "record": self.record,
            "opponentHealthMult": self.opponent_health_mult,
        })

        self._tick = 0
        if self.record:
            self._recording = [result["state"]]

        obs = result["observations"][self.fighter_index]
        self._last_obs = np.array(obs, dtype=np.float32)
        self._cached_opponent_obs = np.array(
            result["observations"][self.opponent_fighter_index], dtype=np.float32
        )

        info = {"state": result["state"]}
        return self._last_obs, info

    def step(self, action: int) -> tuple[np.ndarray, float, bool, bool, dict]:
        """Take one step in the environment.

        Args:
            action: Integer 0-13 representing the discrete action.

        Returns:
            observation, reward, terminated, truncated, info
        """
        action = int(action)
        opponent_action = int(self._get_opponent_action())

        if self.fighter_index == 0:
            actions = [action, opponent_action]
        else:
            actions = [opponent_action, action]

        result = self._send_cmd({"cmd": "step", "actions": actions})
        self._tick = result["info"]["tick"]

        if self.record and "state" in result:
            self._recording.append(result["state"])

        obs = np.array(result["observations"][self.fighter_index], dtype=np.float32)
        self._last_obs = obs
        self._cached_opponent_obs = np.array(
            result["observations"][self.opponent_fighter_index], dtype=np.float32
        )

        reward = float(result["rewards"][self.fighter_index])
        terminated = result["done"]
        truncated = False

        info = {
            "tick": result["info"]["tick"],
            "winner": result["info"].get("winner"),
            "reason": result["info"].get("reason"),
            "damage_dealt": result["info"].get("damage_dealt", [0, 0])[self.fighter_index],
            "damage_received": result["info"].get("damage_dealt", [0, 0])[self.opponent_fighter_index],
            "head_hits": result["info"].get("head_hits", [0, 0])[self.fighter_index],
            "body_hits": result["info"].get("body_hits", [0, 0])[self.fighter_index],
            "blocked": result["info"].get("blocked", [0, 0])[self.fighter_index],
            "countered": result["info"].get("countered", [0, 0])[self.fighter_index],
            "state": result.get("state"),
        }

        # Merge stepInfo from the simulator
        if "stepInfo" in result:
            info["step_info"] = result["stepInfo"]
            counter_key = f"is_counter_{self.fighter_index}"
            if counter_key in result["stepInfo"]:
                info["is_counter"] = result["stepInfo"][counter_key]

        # Override reward if custom reward function provided
        if self.reward_fn is not None and self._last_obs is not None:
            reward = self.reward_fn(self._last_obs, info, terminated)

        return obs, reward, terminated, truncated, info

    def _get_opponent_action(self) -> int:
        """Get the opponent's action based on the configured policy."""
        # Dynamic opponent wrapper (e.g. self-play pool)
        if hasattr(self.opponent_policy, "__call__") and hasattr(self.opponent_policy, "policy"):
            return int(self.opponent_policy(self._cached_opponent_obs))  # type: ignore[union-attr]

        if callable(self.opponent_policy):
            result = self.opponent_policy(self._cached_opponent_obs)
            # SB3 model.predict() returns (action, state) tuple
            return int(result[0]) if isinstance(result, tuple) else int(result)

        if self.opponent_policy == "scripted":
            return self._scripted_opponent_action()
        elif self.opponent_policy == "random":
            return int(np.random.randint(0, 14))
        elif self.opponent_policy == "idle":
            return 0  # Idle — static dummy, no movement
        elif self.opponent_policy == "rotating":
            r = np.random.random()
            if r < 0.6:
                return self._scripted_opponent_action()
            elif r < 0.8:
                return int(np.random.randint(0, 14))
            else:
                return 0
        else:
            # Placeholder for model-based opponent
            return 0  # Idle

    def _scripted_opponent_action(self) -> int:
        """Tactical scripted opponent: faces opponent, blocks, strafes, punches."""
        obs = self._send_cmd({"cmd": "observation", "fighter": self.opponent_fighter_index})
        obs_arr = obs["observation"]

        rel_x = obs_arr[3]   # rel.dot(forward)  / ringRadius
        rel_y = obs_arr[4]   # rel.dot(right)    / ringRadius
        sin_angle = obs_arr[6]
        cos_angle = obs_arr[7]
        angle_to_opponent = np.arctan2(sin_angle, cos_angle)

        distance = np.sqrt(rel_x**2 + rel_y**2) * 700  # ringRadius * 2 = 700
        ring_safety = obs_arr[30]  # ringDistance / ringRadius
        stamina = obs_arr[14]     # normalized stamina

        # Opponent fist activity
        opp_left_active = obs_arr[20]  # opponent leftFist.active
        opp_right_active = obs_arr[23]  # opponent rightFist.active
        opp_punching = opp_left_active > 0.3 or opp_right_active > 0.3

        # 1. Face the opponent first (most important)
        if abs(angle_to_opponent) > 0.25:
            return 5 if angle_to_opponent > 0 else 6  # TurnLeft / TurnRight

        # 2. Avoid ring edge
        if ring_safety < 0.15:
            return 1  # MoveForward (toward center, since we face opponent)

        # 3. Block when opponent is punching and we're in range
        if distance < 130 and opp_punching and np.random.random() < 0.4:
            return 13  # Block

        # 4. At distance: approach with occasional lateral movement
        if distance > 130:
            r = np.random.random()
            if r < 0.65:
                return 1  # MoveForward
            elif r < 0.80:
                return 3  # MoveLeft (strafe)
            else:
                return 4  # MoveRight (strafe)

        # 5. Too close: retreat or block
        if distance < 65:
            r = np.random.random()
            if r < 0.4:
                return 2  # MoveBackward
            elif r < 0.65:
                return 3 + int(np.random.random() < 0.5)  # MoveLeft/Right
            else:
                return 13  # Block

        # 6. In punch range: tactical mix of punch, block, strafe
        r = np.random.random()
        if r < 0.35:
            return 7 if np.random.random() < 0.5 else 8  # PunchLeft / PunchRight
        elif r < 0.50:
            return 13  # Block
        elif r < 0.75:
            return 3 + int(np.random.random() < 0.5)  # MoveLeft/Right (strafe)
        elif r < 0.85:
            return 2  # MoveBackward (create distance)
        else:
            return 1  # MoveForward (close gap)

    def get_recording(self) -> list[dict]:
        """Return the full fight recording (frames of FightState)."""
        if self.record and self._recording:
            return self._recording
        result = self._send_cmd({"cmd": "get_recording"})
        return result.get("recording", [])

    def save_recording(self, filepath: str) -> None:
        """Save the fight recording to a JSON file."""
        recording = self.get_recording()
        os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
        with open(filepath, "w") as f:
            json.dump({
                "fighter_index": self.fighter_index,
                "opponent_policy": str(self.opponent_policy),
                "seed": self._seed,
                "tick_count": len(recording),
                "frames": recording,
            }, f, indent=2)

    def close(self) -> None:
        """Clean up the subprocess."""
        if not self.shared_process and self._process is not None:
            try:
                self._process.stdin.write(json.dumps({"cmd": "close"}) + "\n")
                self._process.stdin.flush()
                self._process.wait(timeout=3)
            except Exception:
                self._process.kill()
            self._process = None
        elif self.shared_process:
            self._release_shared_process()

    def __del__(self):
        self.close()


class DynamicOpponent:
    """Helper for self-play opponent pools.

    Holds a sampled opponent policy and name. The ``sample()`` method can be
    called (e.g. in ``env.reset()``) to draw a new opponent from the pool.
    """

    def __init__(self, pool: Any):
        self.pool = pool
        self.name = "random"
        self.policy: Callable[[np.ndarray], int] = lambda obs: 0

    def sample(self) -> None:
        """Draw a new opponent from the pool."""
        result = self.pool.sample()
        self.name = result.name
        self.policy = result.policy

    def __call__(self, obs: np.ndarray) -> int:
        result = self.policy(obs)
        # SB3 model.predict() returns (action, state) tuple
        if isinstance(result, tuple):
            return int(result[0])
        return int(result)


class BoxingOpponentEnv(gym.Wrapper):
    """Wrapper that sets opponent policy for self-play.

    This wraps BoxingEnv to allow dynamic opponent swapping during training.
    """

    def __init__(self, env: BoxingEnv, opponent_policy_fn):
        """
        Args:
            env: Base BoxingEnv instance.
            opponent_policy_fn: Callable that returns opponent action given observation.
        """
        super().__init__(env)
        self.opponent_policy_fn = opponent_policy_fn

    def step(self, action):
        # Override opponent action
        opponent_action = self.opponent_policy_fn(self.unwrapped)
        self.unwrapped.opponent_policy = "custom"
        # Patch the opponent action retrieval
        original_get = self.unwrapped._get_opponent_action
        self.unwrapped._get_opponent_action = lambda: opponent_action
        result = super().step(action)
        self.unwrapped._get_opponent_action = original_get
        return result


# ── Smoke test ──────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== BoxingEnv Smoke Test ===")

    env = BoxingEnv(fighter_index=0, opponent_policy="scripted", record=True)
    obs, info = env.reset(seed=42)
    print(f"  Reset: obs shape={obs.shape}, obs range=[{obs.min():.2f}, {obs.max():.2f}]")

    total_reward = 0.0
    for i in range(500):
        action = env.action_space.sample()  # Random actions
        obs, reward, terminated, truncated, info = env.step(int(action))
        total_reward += reward
        if i % 100 == 0:
            dmg = info.get("damage_dealt", 0)
            print(f"  Step {i}: reward={reward:.3f}, damage_dealt={dmg:.2f}, done={terminated}")
        if terminated:
            print(f"  Episode ended at tick {info['tick']}: winner={info.get('winner')}, reason={info.get('reason')}")
            break

    print(f"  Total reward: {total_reward:.3f}")
    print(f"  Recording: {len(env.get_recording())} frames")

    env.close()
    print("=== Smoke test complete ===")
