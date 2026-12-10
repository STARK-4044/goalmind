# GoalMind

GoalMind turns a user's goal into a structured, dependency-aware plan. Each plan is a list of numbered steps; each step says which steps it depends on and gives a "done when" check.

The model is **SmolLM2-135M-Instruct** (`HuggingFaceTB/SmolLM2-135M-Instruct`, Apache-2.0), fully fine-tuned on 3,000 synthetic goal/plan pairs. It is small enough to train for free on a Kaggle or Colab GPU. The pipeline lives in [`small/`](small/README.md).

> **Project status:** The SmolLM2 data, training, evaluation and prediction scripts are ready, but no training run has finished yet, so there is no trained checkpoint in this repository. The web UI runs in demo mode until a model is served.

![GoalMind turning a goal into ordered steps](docs/screenshots/plan-light.png)

## Web UI

A chat-style web app in `frontend/` (React 19, HeroUI v3, Tailwind CSS v4, Vite). You type a goal and get back numbered steps, each with its dependencies ("after 2, 3") and a "done when" check. The app keeps chat history, offers light and dark themes, and works on mobile.

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173
```

**Demo mode** is on by default. Plans come from a built-in offline stand-in, and each reply is labelled as a demo. Sign-in is local only and is not real authentication. See [frontend/README.md](frontend/README.md) for details.

| Sign in | New chat |
| --- | --- |
| ![Sign-in screen](docs/screenshots/login.png) | ![Empty chat with suggested goals](docs/screenshots/new-chat.png) |

| Dark theme | Mobile |
| --- | --- |
| ![Plan in dark theme](docs/screenshots/plan-dark.png) | <img src="docs/screenshots/mobile.png" alt="Plan on a phone-sized screen" width="260"> |

## Train the model

Training needs an NVIDIA GPU; a free Kaggle or Colab T4 is enough. On the GPU machine, from the `small/` folder:

```bash
bash run_on_gpu.sh
```

That one command installs packages, validates the data, trains, evaluates against the untrained base model, tries one goal, and packs everything into `goalmind-small-results.tgz`. Step-by-step instructions for Kaggle, Colab, Vast.ai and RunPod are in [small/README.md](small/README.md). To train on Camber, upload `small.zip` and follow [`goalmind_camber.ipynb`](goalmind_camber.ipynb).

Once trained, try it on your own goal:

```bash
python small/scripts/predict.py "Build a recipe manager web app and deploy it"
```

## Repository layout

| Path | Purpose |
| --- | --- |
| `small/` | **Main model:** SmolLM2-135M data, training, evaluation and prediction |
| `small.zip`, `goalmind_camber.ipynb` | Upload bundle and notebook for training on Camber |
| `frontend/` | Web UI (React + HeroUI) |
| `docs/` | Model card and UI screenshots |
| `backend/` | FastAPI inference service (still loads the legacy Qwen model, see below) |
| `scripts/`, `configs/`, `dataset/`, `models/`, `evaluations/`, `experiments/`, `logs/`, `reports/` | Legacy Qwen2.5-3B pipeline |

## Legacy: GoalMind-3B (Qwen2.5-3B-Instruct)

The project started with **Qwen2.5-3B-Instruct** adapted with QLoRA. That pipeline is still in the repository but is no longer the main model: it needs a 16–24 GiB GPU, its pinned weights never finished downloading, no adapter was trained, and Qwen's license allows non-commercial use only.

The FastAPI service in `backend/` was built for this pipeline. It loads `models/base` plus a QLoRA adapter, so it does not serve the SmolLM2 model yet, and the web UI can't use SmolLM2 until it does.

<details>
<summary>Qwen pipeline commands</summary>

Intended for **Linux x86_64, Python 3.11, and an NVIDIA GPU with at least 16 GiB VRAM**. Install a CUDA-compatible PyTorch build first, then:

```bash
python -m pip install -r requirements.txt
python scripts/generate_dataset.py
python scripts/validate_dataset.py
python scripts/download_model.py
python scripts/preflight.py
python scripts/train.py
python scripts/evaluate.py --adapter experiments/qlora-001/best-adapter
```

The pilot dataset has only six examples, below the preflight minimum of 100 train / 20 validation / 20 test.

To run the API (needs complete base weights, a trained adapter, CUDA and an API key):

```bash
export GOALMIND_BASE="models/base"
export GOALMIND_ADAPTER="models/final"
export GOALMIND_API_KEY="<secret>"
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

All routes except `GET /health` require the `X-API-Key` header. Keep the server bound to localhost. See the [API documentation](API_DOCUMENTATION.md), [environment setup](environment_setup.md), [training guide](TRAINING_GUIDE.md) and [deployment guide](DEPLOYMENT_GUIDE.md).

</details>

## License and attribution

SmolLM2-135M-Instruct is Apache-2.0. The legacy Qwen2.5-3B-Instruct model is under the Qwen Research License (non-commercial only). See [LICENSE_AND_ATTRIBUTION.md](LICENSE_AND_ATTRIBUTION.md) before redistributing model files or adapters.
