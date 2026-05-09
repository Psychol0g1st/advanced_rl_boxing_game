"""
FastAPI inference server for the trained PPO boxing model.

Loads a Stable-Baselines3 PPO checkpoint and serves predictions via HTTP.
The frontend calls this to get actions for the AI-controlled fighter.

Usage:
    uv run python -m inference_server
    uv run python -m inference_server --checkpoint checkpoints/basic_v1.zip --port 8001
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict

# ── PPO inference with SB3 ──────────────────────────────────────────

_MODEL = None
_MODEL_PATH: Path | None = None


def load_model(checkpoint_path: Path):
    """Load a PPO model from a checkpoint file."""
    # Lazy import so SB3/torch only load when the server actually starts
    from stable_baselines3 import PPO

    global _MODEL, _MODEL_PATH
    if not checkpoint_path.exists():
        # Try with .zip extension
        zip_path = checkpoint_path.with_suffix(".zip")
        if zip_path.exists():
            checkpoint_path = zip_path
        else:
            raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")

    logging.info("Loading model from %s ...", checkpoint_path)
    _MODEL = PPO.load(str(checkpoint_path), device="cpu")
    _MODEL_PATH = checkpoint_path
    logging.info("Model loaded successfully.")


class PredictRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": {"observation": [0.0] * 35}}
    )

    observation: list[float]


class PredictResponse(BaseModel):
    action: int
    action_name: str
    model_path: str | None = None


# ── Lifespan ────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the model on startup."""
    checkpoint = app.state.checkpoint
    load_model(checkpoint)
    yield


# ── FastAPI app ─────────────────────────────────────────────────────

def create_app(checkpoint: Path) -> FastAPI:
    app = FastAPI(
        title="RL Boxing Inference",
        description="PPO model inference for the 2D boxing arena.",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.state.checkpoint = checkpoint

    # CORS: allow the SvelteKit dev server and production
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health():
        return {
            "status": "ok",
            "model_loaded": _MODEL is not None,
            "checkpoint": str(_MODEL_PATH) if _MODEL_PATH else None,
        }

    # Action name mapping (copied from types.ts ACTION_NAMES)
    ACTION_NAMES: dict[int, str] = {
        0: "Idle",
        1: "MoveForward",
        2: "MoveBackward",
        3: "MoveLeft",
        4: "MoveRight",
        5: "TurnLeft",
        6: "TurnRight",
        7: "PunchLeft",
        8: "PunchRight",
        9: "MoveForwardTurnLeft",
        10: "MoveForwardTurnRight",
        11: "MoveBackwardTurnLeft",
        12: "MoveBackwardTurnRight",
    }

    @app.post("/predict", response_model=PredictResponse)
    async def predict(request: PredictRequest):
        """Predict an action from an observation vector.

        The observation must be a 35-dim float list in [-1, 1],
        matching the BoxingEnv observation space.
        """
        if _MODEL is None:
            raise HTTPException(status_code=503, detail="Model not loaded yet")

        obs = request.observation

        if len(obs) != 35:
            raise HTTPException(
                status_code=400,
                detail=f"Observation must be 35-dimensional, got {len(obs)}",
            )

        obs_arr = np.array(obs, dtype=np.float32).reshape(1, -1)

        # Clamp to valid range
        obs_arr = np.clip(obs_arr, -1.0, 1.0)

        # Predict with the PPO policy (deterministic = no exploration noise)
        action, _states = _MODEL.predict(obs_arr, deterministic=True)
        action = int(action[0])

        return PredictResponse(
            action=action,
            action_name=ACTION_NAMES.get(action, "Unknown"),
            model_path=str(_MODEL_PATH) if _MODEL_PATH else None,
        )

    return app


# ── CLI ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="RL Boxing Inference Server")
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=Path(__file__).resolve().parents[1]
        / "checkpoints"
        / "movement_v1.zip",
        help="Path to the PPO checkpoint (.zip)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8001,
        help="Port to listen on (default: 8001)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="Host to bind to (default: 127.0.0.1)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    app = create_app(args.checkpoint)

    import uvicorn
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
