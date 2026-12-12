# GoalMind

GoalMind turns a goal into a step-by-step plan. You type something like *"build a todo app with React in 2 weeks"* and get back a short analysis, clarifying questions, and a list of tasks with dependencies and a "done when" check for each. It also answers follow-ups ("explain step 2", "add a step for testing", "make it shorter"), small talk, and basic Python syntax questions.

The model is **SmolLM2-360M-Instruct**, fully fine-tuned on about 11,400 conversations written by a teacher model (Qwen2.5-7B-Instruct). It is small enough to run on an ordinary laptop CPU. The trained model is published on Hugging Face as [stark404/goalmind-v2-360m](https://huggingface.co/stark404/goalmind-v2-360m). The web app is a ChatGPT-style chat built with React and HeroUI, with sign-in and chat history stored in Supabase.

![GoalMind turning a goal into ordered steps](docs/screenshots/plan-light.png)

## How it fits together

```
Browser (frontend/, Vite + React + HeroUI)
   │  sign-in, chat history  ──►  Supabase (Auth + Postgres)
   │  /api/goal/decompose
   ▼
Model server (small/server.py, FastAPI, CPU)
   └── small/outputs/v2-360m   (the trained model)
```

| Sign in | New chat |
| --- | --- |
| ![Sign-in screen](docs/screenshots/login.png) | ![Empty chat with suggested goals](docs/screenshots/new-chat.png) |

| Dark theme | Mobile |
| --- | --- |
| ![Plan in dark theme](docs/screenshots/plan-dark.png) | <img src="docs/screenshots/mobile.png" alt="Plan on a phone-sized screen" width="260"> |

## Run it locally

You need **Python 3.10+**, **Node.js 20+**, and a **Supabase project**. No GPU is needed.

### 1. Get the model

The trained model is on Hugging Face: [stark404/goalmind-v2-360m](https://huggingface.co/stark404/goalmind-v2-360m) (about 720 MB, not stored on GitHub). Download it into `small/outputs/v2-360m`:

```powershell
cd small
pip install -U huggingface_hub
hf download stark404/goalmind-v2-360m --local-dir outputs/v2-360m
```

Or clone it with git (needs [Git LFS](https://git-lfs.com), otherwise you only get small placeholder files):

```powershell
git lfs install
git clone https://huggingface.co/stark404/goalmind-v2-360m small/outputs/v2-360m
```

If you trained the model yourself, unpack it from the results archive instead: `tar -xzf goalmind-v2-results.tgz outputs/v2-360m` (run inside `small`).

### 2. Set up Supabase (once)

In the Supabase dashboard, open **SQL Editor**, paste the contents of `frontend/supabase/schema.sql`, and run it. This creates the `chats` and `messages` tables with row-level security, so each user only sees their own chats. If the app later says it can't find `public.messages`, run this as well:

```sql
notify pgrst, 'reload schema';
```

Under **Project Settings → API**, copy the **project URL** and the **publishable key** (`sb_publishable_...`). You need both in the next steps. Never use the secret key or the database password in this project.

### 3. Start the model server

```powershell
cd small
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-server.txt

$env:SUPABASE_URL = "https://<your-project-ref>.supabase.co"
$env:SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."
$env:GOALMIND_MODEL = "outputs\v2-360m"
uvicorn server:app --host 127.0.0.1 --port 8000
```

- The venv and `pip install` lines are only needed the first time. After that, just activate the venv, set the variables and start uvicorn.
- On macOS or Linux, use `source .venv/bin/activate` and `export NAME=value` instead.
- To check it's working, open http://127.0.0.1:8000/health. It should report `"format": 2`.

Optional server settings:

| Variable | Default | Meaning |
| --- | --- | --- |
| `GOALMIND_MODEL` | `outputs/goalmind-small` | Model folder to load |
| `GOALMIND_RATE_LIMIT` | `20` | Requests per minute per user |
| `ALLOWED_ORIGINS` | *(none)* | Comma-separated origins for CORS; only needed if the frontend is not served through the Vite proxy |

### 4. Start the web app

Create `frontend/.env.local`. Don't commit it: make sure `.env.local` is listed in `.gitignore`.

```
VITE_SUPABASE_URL=https://<your-project-ref>.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
```

Then, in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173, sign up, and confirm your email. Then sign in and check that **Settings → Demo mode is off**. The dev server forwards `/api` to the model server on port 8000, so the two need no extra configuration.

Each answer takes roughly 10–30 seconds on a laptop CPU.

## What to expect

These are the results on 580 held-out test conversations. "Unseen topics" are goal categories the model never saw in training.

| | v2-360m |
| --- | --- |
| Valid output (plans and replies) | 92–100% across all groups |
| Plan quality, seen topics (1–5, graded by the teacher; teacher itself scores 4.5) | 4.22 |
| Plan quality, unseen topics | 4.01 |
| Follow-up requests to change the plan actually carried out | 48% |
| Python syntax answers that include a code example | 15% |

Plans are its strength. Changing a plan on request and Python syntax explanations are weaker, and syntax explanations can be wrong. GoalMind can make mistakes, so check important plans before acting on them.

**Tips for good results**
- Describe one concrete goal, ideally with a deadline.
- For follow-ups, name the step ("explain t2", "remove the testing step") rather than just "ok next".

## Training

For how the model, data pipeline and training methods work, see [`TRAINING_ARCHITECTURE.md`](TRAINING_ARCHITECTURE.md).

Training runs on a rented 24 GB GPU (we used Vast.ai) and takes about 2–2.5 hours end to end. That covers generating the data with the teacher model, training the 135M and 360M models, and evaluating them. See [`small/V2_GUIDE.md`](small/V2_GUIDE.md) for the full steps. The short version, on the GPU machine:

```bash
git clone <this repo> goalmind && cd goalmind/small
nohup bash run_v2_on_gpu.sh > run_v2.log 2>&1 &
tail -f run_v2.log
```

When it finishes, download `goalmind-v2-results.tgz` before deleting the instance. Deleting the instance wipes its disk.

The older v1 pipeline (template data, SmolLM2-135M) is still available: see [`small/README.md`](small/README.md) for running it on Kaggle, Colab, Vast or RunPod.

## Repository layout

| Path | Purpose |
| --- | --- |
| `small/server.py` | FastAPI model server (Supabase sign-in check, rate limit, plan repair) |
| `small/distill/` | Teacher-model data generation (goals, plans, follow-ups, Python syntax) |
| `small/scripts/` | Training, evaluation, and shared format helpers |
| `small/run_v2_on_gpu.sh` | One-command GPU pipeline: data → train → evaluate → pack results |
| `small/outputs/` | Trained models and evaluation reports (not in git) |
| `small/README.md`, `small/run_on_gpu.sh` | v1 pipeline (template data, SmolLM2-135M) |
| `goalmind_camber.ipynb` | Notebook for training v1 on Camber |
| `frontend/` | React + HeroUI chat app |
| `frontend/supabase/schema.sql` | Database tables and security policies |
| `docs/screenshots/` | UI screenshots used in this README |

## License

The base model (SmolLM2) and the teacher (Qwen2.5-7B-Instruct) are both Apache-2.0. Check their licenses before redistributing model files.
