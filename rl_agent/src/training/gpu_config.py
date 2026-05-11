"""
GPU device detection and optimization utilities.

Detects available GPU, configures PyTorch for optimal performance on NVIDIA hardware,
and provides device-aware helpers for SB3 training.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import torch
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class GPUInfo:
    """Detected GPU hardware capabilities."""
    available: bool
    name: str
    memory_mb: int
    compute_capability: tuple[int, int] | None
    cuda_version: str
    pytorch_cuda: str

    @property
    def memory_gb(self) -> float:
        return self.memory_mb / 1024


def detect_gpu() -> GPUInfo:
    """Detect and report GPU capabilities."""
    if not torch.cuda.is_available():
        return GPUInfo(
            available=False,
            name="N/A",
            memory_mb=0,
            compute_capability=None,
            cuda_version="N/A",
            pytorch_cuda=str(torch.version.cuda or "N/A"),
        )

    props = torch.cuda.get_device_properties(0)
    return GPUInfo(
        available=True,
        name=torch.cuda.get_device_name(0) or "Unknown",
        memory_mb=props.total_memory // (1024 * 1024),
        compute_capability=(props.major, props.minor),
        cuda_version=str(torch.version.cuda or "N/A"),
        pytorch_cuda=str(torch.version.cuda or "N/A"),
    )


def configure_gpu() -> GPUInfo:
    """Configure PyTorch for optimal GPU performance.

    Applies:
      - cuDNN auto-tuner for fastest convolution algorithms
      - TF32 for Ampere+ GPUs (faster matmuls with minimal precision loss)
      - Memory allocator configuration for reduced fragmentation
      - Warns if CUDA is not available

    Returns:
        GPUInfo with detected hardware details.
    """
    info = detect_gpu()

    if not info.available:
        logger.warning("CUDA GPU not available — training will run on CPU (SLOW)")
        return info

    # cuDNN auto-tuner: finds fastest algorithm for input sizes
    torch.backends.cudnn.benchmark = True
    torch.backends.cudnn.deterministic = False

    # TF32: enabled by default on Ampere+, good speedup for MLPs
    if info.compute_capability and info.compute_capability[0] >= 8:
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True
        logger.info("TF32 enabled for faster matmuls on Ampere+ GPU")

    # Memory configuration
    try:
        torch.cuda.set_per_process_memory_fraction(0.95)
    except Exception:
        pass

    logger.info(
        "GPU configured: %s (%d MB VRAM, CC %d.%d, CUDA %s)",
        info.name, info.memory_mb,
        info.compute_capability[0] if info.compute_capability else 0,
        info.compute_capability[1] if info.compute_capability else 0,
        info.cuda_version,
    )

    allocated = torch.cuda.memory_allocated() / (1024 * 1024)
    reserved = torch.cuda.memory_reserved() / (1024 * 1024)
    logger.info("GPU memory — allocated: %.0f MB, reserved: %.0f MB", allocated, reserved)

    return info


def get_training_device(prefer_gpu: bool = True) -> torch.device:
    """Get the optimal device for training.

    NOTE: SB3 recommends CPU for MLP policies. GPU only benefits CNN/LSTM policies
    or custom training loops with large batch sizes.

    Args:
        prefer_gpu: If True and GPU available, return CUDA device.

    Returns:
        torch.device for training.
    """
    if prefer_gpu and torch.cuda.is_available():
        return torch.device("cuda", 0)
    return torch.device("cpu")


def get_optimal_parallel_envs(gpu_info: GPUInfo | None = None) -> int:
    """Recommend number of parallel environments based on hardware.

    More parallel envs = better CPU utilization for TS simulation.
    GPU VRAM is used as a rough proxy for overall system capability.
    """
    if gpu_info is None:
        gpu_info = detect_gpu()

    if not gpu_info.available:
        return 4

    mem = gpu_info.memory_gb
    if mem < 4:
        return 4
    elif mem < 8:
        return 8
    elif mem < 16:
        return 16
    else:
        return 24


def get_optimal_batch_size(gpu_info: GPUInfo | None = None) -> int:
    """Recommend batch size for PPO based on GPU VRAM."""
    if gpu_info is None:
        gpu_info = detect_gpu()

    mem = gpu_info.memory_gb if gpu_info.available else 0
    if mem < 4:
        return 64
    elif mem < 8:
        return 128
    elif mem < 16:
        return 256
    else:
        return 512


def profile_model_memory(device: torch.device | None = None) -> dict:
    """Profile GPU memory usage for the default PPO network."""
    if device is None:
        device = get_training_device()

    if device.type != "cuda":
        return {"device": "cpu", "note": "No GPU profiling available"}

    torch.cuda.reset_peak_memory_stats()
    torch.cuda.empty_cache()

    from stable_baselines3.common.torch_layers import MlpExtractor
    from gymnasium.spaces import Box

    obs_space = Box(low=-1.0, high=1.0, shape=(35,), dtype=np.float32)

    net = MlpExtractor(
        feature_dim=256,
        net_arch={"pi": [256, 256], "vf": [256, 256]},
        activation_fn=torch.nn.ReLU,
        device=device,
    )

    batch = torch.randn(256, 256, device=device)
    _ = net(batch)

    peak = torch.cuda.max_memory_allocated() / (1024 * 1024)
    allocated = torch.cuda.memory_allocated() / (1024 * 1024)

    del net, batch
    torch.cuda.empty_cache()

    return {
        "device": str(device),
        "model_peak_mb": round(peak, 1),
        "model_allocated_mb": round(allocated, 1),
    }


def benchmark_gpu_vs_cpu(iterations: int = 1000, batch_size: int = 256) -> dict:
    """Quick benchmark comparing GPU vs CPU for MLP forward/backward passes."""
    device_gpu = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    device_cpu = torch.device("cpu")

    class PPONet(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.shared = torch.nn.Sequential(
                torch.nn.Linear(256, 256),
                torch.nn.ReLU(),
            )
            self.actor = torch.nn.Sequential(
                torch.nn.Linear(256, 256),
                torch.nn.ReLU(),
                torch.nn.Linear(256, 13),
            )
            self.critic = torch.nn.Sequential(
                torch.nn.Linear(256, 256),
                torch.nn.ReLU(),
                torch.nn.Linear(256, 1),
            )

        def forward(self, x):
            features = self.shared(x)
            return self.actor(features), self.critic(features)

    results = {}

    for label, device in [("cpu", device_cpu), ("gpu", device_gpu)]:
        if device.type == "cuda" and not torch.cuda.is_available():
            results[label] = {"time_ms": None, "note": "CUDA not available"}
            continue

        model = PPONet().to(device)
        optimizer = torch.optim.Adam(model.parameters(), lr=3e-4)
        x = torch.randn(batch_size, 256, device=device)

        # Warmup
        for _ in range(10):
            actor_out, critic_out = model(x)
            loss = actor_out.mean() + critic_out.mean()
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

        import time
        t0 = time.perf_counter()

        for _ in range(iterations):
            actor_out, critic_out = model(x)
            loss = actor_out.mean() + critic_out.mean()
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

        if device.type == "cuda":
            torch.cuda.synchronize()

        elapsed = time.perf_counter() - t0
        ms_per_iter = (elapsed / iterations) * 1000

        results[label] = {
            "time_ms": round(ms_per_iter, 3),
            "total_s": round(elapsed, 2),
            "iterations": iterations,
        }

        del model, optimizer

    if "gpu" in results and results["gpu"]["time_ms"] is not None:
        cpu_time = results["cpu"]["time_ms"]
        gpu_time = results["gpu"]["time_ms"]
        results["speedup"] = round(cpu_time / gpu_time, 1) if cpu_time > 0 else 1.0

    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    info = configure_gpu()
    print(f"\nGPU: {info.name} ({info.memory_mb} MB, CUDA {info.cuda_version})")
    print(f"Optimal parallel envs: {get_optimal_parallel_envs(info)}")
    print(f"Optimal batch size: {get_optimal_batch_size(info)}")

    print("\nProfiling model memory...")
    mem = profile_model_memory()
    for k, v in mem.items():
        print(f"  {k}: {v}")

    print("\nBenchmarking GPU vs CPU...")
    bench = benchmark_gpu_vs_cpu(iterations=500)
    for device, stats in bench.items():
        if isinstance(stats, dict):
            print(f"  {device}: {stats}")
        else:
            print(f"  {device}: {stats}")
