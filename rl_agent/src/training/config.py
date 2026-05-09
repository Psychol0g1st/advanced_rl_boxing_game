"""
Training configuration dataclasses for the boxing RL pipeline.

All hyperparameters live here for single-source-of-truth and easy A/B testing.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PPOConfig:
    """PPO hyperparameters (compatible with Stable-Baselines3)."""
    # Network
    policy: str = "MlpPolicy"
    net_arch: dict = field(default_factory=lambda: {"pi": [256, 256], "vf": [256, 256]})

    # Optimization
    learning_rate: float = 3e-4
    n_steps: int = 2048
    batch_size: int = 64
    n_epochs: int = 10
    gamma: float = 0.99
    gae_lambda: float = 0.95
    clip_range: float = 0.2
    normalize_advantage: bool = True
    ent_coef: float = 0.01
    vf_coef: float = 0.5
    max_grad_norm: float = 0.5

    # Training
    total_timesteps: int = 2_000_000
    device: str = "auto"
    verbose: int = 1
    tensorboard_log: str = "./logs/"

    def to_dict(self) -> dict:
        """Convert to SB3-compatible kwargs dict."""
        return {
            "policy": self.policy,
            "learning_rate": self.learning_rate,
            "n_steps": self.n_steps,
            "batch_size": self.batch_size,
            "n_epochs": self.n_epochs,
            "gamma": self.gamma,
            "gae_lambda": self.gae_lambda,
            "clip_range": self.clip_range,
            "normalize_advantage": self.normalize_advantage,
            "ent_coef": self.ent_coef,
            "vf_coef": self.vf_coef,
            "max_grad_norm": self.max_grad_norm,
            "device": self.device,
            "verbose": self.verbose,
            "tensorboard_log": self.tensorboard_log,
            "policy_kwargs": {"net_arch": self.net_arch},
        }


@dataclass
class EnvConfig:
    """Environment configuration."""
    max_episode_ticks: int = 3600  # 60 seconds at 60 FPS
    parallel_envs: int = 4
    opponent_swap_freq: int = 50  # Episodes before opponent change


@dataclass
class CurriculumConfig:
    """Curriculum learning configuration."""
    stages: list[str] = field(default_factory=lambda: [
        "movement",    # No punching, learn ring control
        "dummy",       # Static opponent, learn range
        "scripted",    # Scripted opponent, learn defense
    ])
    timesteps_per_stage: list[int] = field(default_factory=lambda: [
        500_000,
        500_000,
        1_000_000,
    ])
    win_rate_threshold: float = 0.6  # Advance to next stage when win rate > this


# Style-specific PPO adjustments
STYLE_PPO_OVERRIDES = {
    "aggressive": {"ent_coef": 0.015, "learning_rate": 5e-4},
    "counter":    {"ent_coef": 0.02,  "learning_rate": 2e-4},
    "defensive":  {"ent_coef": 0.008, "learning_rate": 2e-4},
    "balanced":   {"ent_coef": 0.01,  "learning_rate": 3e-4},
}
