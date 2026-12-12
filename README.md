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

That one command installs packages, validates the data, trains, evaluates against the untrained base model, tries one goal, and packs everything into `goalmind-small-results.tgz`. Step-by-step instructions for Kaggle, Colab, Vast.ai and RunPod are in [small/README.md](small/README.md). To train on Camber, build the upload bundle with `git archive -o small.zip HEAD small`, upload it and follow [`goalmind_camber.ipynb`](goalmind_camber.ipynb).

Once trained, try it on your own goal:

```bash
python small/scripts/predict.py "Build a recipe manager web app and deploy it"
```

## Repository layout

| Path | Purpose |
| --- | --- |
| `small/` | **Main model:** SmolLM2-135M data, training, evaluation and prediction |
| `goalmind_camber.ipynb` | Notebook for training on Camber |
| `frontend/` | Web UI (React + HeroUI) |
| `docs/` | UI screenshots |
| `TRAINING_ARCHITECTURE.md` | How v1 and v2 were built and trained, with results |

## History

The project started with a QLoRA fine-tune of Qwen2.5-3B-Instruct. It never trained, and its files were removed from the repository; see [TRAINING_ARCHITECTURE.md](TRAINING_ARCHITECTURE.md#9-history-v1-and-the-original-3b-plan).

## License and attribution

SmolLM2-135M-Instruct and SmolLM2-360M-Instruct are Apache-2.0.
