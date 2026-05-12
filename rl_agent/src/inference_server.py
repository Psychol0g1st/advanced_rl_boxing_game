"""FastAPI inference server for the trained PPO boxing model.

Loads a Stable-Baselines3 PPO checkpoint and serves predictions via HTTP.
The frontend calls this to get actions for the AI-controlled fighter.

Usage:
    uv run python -m inference_server
    uv run python -m inference_server --checkpoint checkpoints/dummy_v1.zip --port 8001

Endpoints:
    GET  /health            — server status & current checkpoint
    GET  /checkpoints       — list available .zip checkpoints
    POST /load-checkpoint   — hot-swap the loaded model
    POST /predict           — predict an action from an observation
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
_CHECKPOINTS_DIR: Path | None = None


def load_model(checkpoint_path: Path):
    """Load a PPO model from a checkpoint file."""
    from stable_baselines3 import PPO

    global _MODEL, _MODEL_PATH
    if not checkpoint_path.exists():
        zip_path = checkpoint_path.with_suffix(".zip")
        if zip_path.exists():
            checkpoint_path = zip_path
        else:
            raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")

    logging.info("Loading model from %s ...", checkpoint_path)
    _MODEL = PPO.load(str(checkpoint_path), device="cpu")
    _MODEL_PATH = checkpoint_path
    logging.info("Model loaded successfully.")


def list_checkpoints(checkpoints_dir: Path) -> list[dict]:
    """List available .zip checkpoint files with metadata."""
    if not checkpoints_dir.exists():
        return []
    results = []
    for f in sorted(checkpoints_dir.glob("*.zip")):
        stat = f.stat()
        name = f.stem  # filename without .zip
        # Parse step count from names like "dummy_50000_steps"
        steps = None
        if "_steps" in name:
            try:
                steps = int(name.split("_")[1])
            except (IndexError, ValueError):
                pass
        results.append({
            "filename": f.name,
            "name": name,
            "steps": steps,
            "size_bytes": stat.st_size,
            "modified": stat.st_mtime,
            "is_final": name.endswith("_v1"),
        })
    return results


class PredictRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": {"observation": [0.0] * 37}}
    )

    observation: list[float]


class PredictResponse(BaseModel):
    action: int
    action_name: str
    model_path: str | None = None


class LoadCheckpointRequest(BaseModel):
    filename: str  # e.g. "dummy_v1.zip"


# ── Lifespan ────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the default model on startup."""
    global _CHECKPOINTS_DIR
    _CHECKPOINTS_DIR = app.state.checkpoints_dir
    checkpoint = app.state.checkpoint
    if checkpoint and checkpoint.exists():
        load_model(checkpoint)
    else:
        logging.warning("No default checkpoint found at %s — use /load-checkpoint to load one.", checkpoint)
    yield


# ── FastAPI app ─────────────────────────────────────────────────────

def create_app(checkpoint: Path | None = None, checkpoints_dir: Path | None = None) -> FastAPI:
    app = FastAPI(
        title="RL Boxing Inference",
        description="PPO model inference for the 2D boxing arena.",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.state.checkpoint = checkpoint
    app.state.checkpoints_dir = checkpoints_dir or (Path(__file__).resolve().parents[1] / "checkpoints")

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
            "checkpoint": str(_MODEL_PATH.name) if _MODEL_PATH else None,
            "checkpoint_path": str(_MODEL_PATH) if _MODEL_PATH else None,
        }

    @app.get("/checkpoints")
    async def checkpoints():
        """List available .zip checkpoint files."""
        cdir = app.state.checkpoints_dir
        return {
            "checkpoints_dir": str(cdir),
            "checkpoints": list_checkpoints(cdir),
            "current": str(_MODEL_PATH.name) if _MODEL_PATH else None,
        }

    @app.post("/load-checkpoint")
    async def load_checkpoint_endpoint(request: LoadCheckpointRequest):
        """Hot-swap the loaded model to a different checkpoint."""
        cdir = app.state.checkpoints_dir
        target = cdir / request.filename
        try:
            load_model(target)
            return {
                "status": "ok",
                "checkpoint": str(_MODEL_PATH.name),
                "checkpoint_path": str(_MODEL_PATH),
            }
        except FileNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to load checkpoint: {e}")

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
        13: "Block",
    }

    @app.post("/predict", response_model=PredictResponse)
    async def predict(request: PredictRequest):
        """Predict an action from an observation vector.

        The observation must be a 37-dim float list in [-1, 1],
        matching the BoxingEnv observation space.
        """
        if _MODEL is None:
            raise HTTPException(status_code=503, detail="Model not loaded yet")

        obs = request.observation

        if len(obs) != 37:
            raise HTTPException(
                status_code=400,
                detail=f"Observation must be 37-dimensional, got {len(obs)}",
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
        / "dummy_v1.zip",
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
