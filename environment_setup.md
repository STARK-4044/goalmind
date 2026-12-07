# Environment setup

## Local audit

Audited 2026-12-05 on Windows 11 build 26200, Python 3.13.11, 7.38 GiB RAM, and 49.0 GiB free disk space. No NVIDIA GPU, `nvidia-smi`, or CUDA-enabled PyTorch was detected. The installed PyTorch is CPU-only (`2.11.0+cpu`).

This host is suitable for authoring and validating small data-generation/validation code, but not QLoRA training of a 3B model. The installed Python 3.13 / Transformers 5 stack is not the chosen training environment; use Linux x86_64 and Python 3.11 for the GPU run. `requirements.txt` reflects the versions present at audit time as a starting point for the Linux image, not a claim of tested CUDA compatibility. Install a PyTorch wheel matched to the actual CUDA driver first. Do not infer that BitsAndBytes works from its package being installed: verify import, CUDA detection, and a tiny 4-bit load on the target host.

## GPU preflight before training

1. Use an already available Linux NVIDIA machine or a user-approved cloud GPU. No paid instance may be launched without explicit approval.
2. Record GPU model/VRAM, driver, CUDA runtime, RAM, and free disk.
3. Create a Python 3.11 virtual environment, install matching PyTorch, then install `requirements.txt`.
4. Verify `torch.cuda.is_available()`, `bitsandbytes` 4-bit loading, and one forward/backward step on a tiny pilot before any full run.
5. Save exact package versions and the model revision with the experiment artifacts.
