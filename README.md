# GoalMind-3B

GoalMind-3B is a prototype for turning a user's goal into a structured, dependency-aware plan. The intended model is Qwen2.5-3B-Instruct, adapted with QLoRA and exposed through a local FastAPI service.

> **Project status:** This repository contains a small, synthetic pilot dataset and the scripts for validation, training, evaluation, and serving. It does not contain a completed fine-tune: the pinned base-model weights are incomplete, no adapter has been trained, and baseline inference has not run. The current pilot is too small to pass the training preflight.

## What works now

- Generate and structurally validate the six-example synthetic pilot.
- Prepare and run model download, GPU preflight, QLoRA training, and comparative evaluation on a suitable machine.
- Run a FastAPI service after the base weights and a trained adapter are available.

Training, inference, and deployment are currently blocked by missing model weights and a trained adapter. The local audit machine has no CUDA GPU. No paid GPU or public deployment has been used.

## Quick start: dataset pilot

Python 3 can run the standard-library dataset scripts. Training uses a separate Python 3.11 environment. From the repository root:

```powershell
python scripts/generate_dataset.py
python scripts/validate_dataset.py
```

The generator rewrites `dataset/train.jsonl`, `dataset/validation.jsonl`, `dataset/test.jsonl`, and `dataset/dataset_statistics.json`. The examples are synthetic and are not ready for training without review and expansion.

## GPU training and evaluation

Training is intended for **Linux x86_64, Python 3.11, and an NVIDIA GPU with at least 16 GiB VRAM** (24 GiB recommended). Use an authorized machine and check the base-model license before downloading or using it. Install a PyTorch build compatible with the machine's CUDA driver first, then install the project dependencies:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
# Install the CUDA-compatible PyTorch build for your machine first.
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`; the training stack is not intended to run on Windows.

After reviewing and expanding the dataset to meet the preflight minimums (100 train / 20 validation / 20 test examples), run:

```bash
python scripts/download_model.py
python scripts/validate_dataset.py
python scripts/preflight.py
python scripts/train.py
python scripts/evaluate.py --adapter experiments/qlora-001/best-adapter
```

The download script fetches the pinned Qwen2.5-3B-Instruct snapshot into `models/base/`. Preflight checks CUDA, VRAM, free disk, BitsAndBytes, and dataset size; it does not replace a one-step GPU smoke test or data-quality review. Training outputs are written under `experiments/qlora-001/`. Baseline inference is also available with `python scripts/baseline.py`, once the base weights are complete and a CUDA GPU is available.

See [environment setup](environment_setup.md), the [training guide](TRAINING_GUIDE.md), and the [deployment guide](DEPLOYMENT_GUIDE.md) for requirements and cautions.

## Local API

The API requires complete base weights, a trained adapter, CUDA, and a configured API key. Set the paths if they differ from the defaults, and provide a long, secret key through the environment:

```bash
export GOALMIND_BASE="models/base"
export GOALMIND_ADAPTER="models/final"
export GOALMIND_API_KEY="<secret>"
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

All routes except `GET /health` require the `X-API-Key` header. Keep the development server bound to localhost; its in-process rate limit is not suitable for public or multi-worker deployment. See [API documentation](API_DOCUMENTATION.md) before integrating a client.

## Repository layout

| Path | Purpose |
| --- | --- |
| `backend/` | FastAPI inference service |
| `configs/` | Model and training configuration |
| `dataset/` | Pilot JSONL splits, dataset card, and reports |
| `docs/` | Model card |
| `evaluations/` | Locked prompts and generated evaluation results |
| `experiments/`, `logs/`, `reports/` | Training runs, logs, and reports |
| `models/base/` | Pinned base-model snapshot metadata and files |
| `models/adapters/`, `models/final/` | Adapter locations |
| `scripts/` | Dataset, download, training, preflight, and evaluation tools |

## License and attribution

Review [LICENSE_AND_ATTRIBUTION.md](LICENSE_AND_ATTRIBUTION.md) and the model's own license before downloading, training, or redistributing model files or adapters. The base model is subject to non-commercial terms; this project does not grant broader rights.
