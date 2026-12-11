# GoalMind web

Login and a ChatGPT-style chat for GoalMind, built with **HeroUI v3** (React 19, Tailwind CSS v4, Vite).
**Supabase** handles sign-up/login and stores chats; the **GoalMind-small** model runs in `small/server.py`.

![A goal turned into ordered steps](../docs/screenshots/plan-light.png)

| Sign in | New chat |
| --- | --- |
| ![Sign-in screen](../docs/screenshots/login.png) | ![Empty chat with suggested goals](../docs/screenshots/new-chat.png) |

| Dark theme | Mobile |
| --- | --- |
| ![Plan in dark theme](../docs/screenshots/plan-dark.png) | <img src="../docs/screenshots/mobile.png" alt="Plan on a phone-sized screen" width="260"> |

```
Browser (this app) ──► Supabase: sign up / log in, chats + messages (Postgres, row-level security)
        │
        └─ /api ──► small/server.py (FastAPI): checks the Supabase login token, runs the model on CPU
```

## One-time setup

**1. Create the tables.** In the Supabase dashboard: **SQL Editor → New query**, paste `supabase/schema.sql`, click **Run**.

**2. Point email links at this app.** In **Authentication → URL Configuration**, set **Site URL** to `http://localhost:5173` and add it under **Redirect URLs**. Otherwise the confirmation email links to `localhost:3000`.

Supabase's built-in email sender only allows a few emails per hour. For quick testing you can turn off **Confirm email** under **Authentication → Sign In / Providers → Email**. Turn it back on (and add your own SMTP) before real users sign up.

**3. Keys.** `frontend/.env.local` already holds your project URL and **publishable** key. That key is meant to be public. Never put the **secret** key or the database password in the frontend.

## Run it (two terminals)

**Terminal 1: model server** (from the `small` folder):
```powershell
cd small
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-server.txt
$env:SUPABASE_URL="https://nzekpywvzqpfeyycruuf.supabase.co"
$env:SUPABASE_PUBLISHABLE_KEY="sb_publishable_OC0B0ayY8t_IU3e6aXI8jQ_dTGTnjZH"
uvicorn server:app --host 127.0.0.1 --port 8000
```
Check it at http://127.0.0.1:8000/health: you should see `"status":"ok"`.

**Terminal 2: web app** (from the `frontend` folder):
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173, create an account, confirm the email, and send a goal.

Each plan takes about 5–10 seconds on a laptop CPU. To try the UI without the model server: account menu → **Settings** → **Demo mode**.

## What's where

| File | Purpose |
|---|---|
| `supabase/schema.sql` | `chats` and `messages` tables; row-level security so each user only sees their own |
| `src/lib/supabase.ts` | Supabase client, session token for the model server, friendly auth error messages |
| `src/lib/chats.ts` | Load, create and delete chats and messages in Supabase |
| `src/lib/api.ts` | Calls `POST /api/goal/decompose` with the user's login token |
| `src/components/LoginScreen.tsx` | Sign in / create account / "check your email" |
| `src/components/ChatScreen.tsx` | Sidebar, chat thread, saving in the background |
| `src/components/PlanView.tsx` | Renders a plan as numbered steps with "after" links |
| `../small/server.py` | FastAPI model server with Supabase token check and per-user rate limit |

## Deploying later

- **Frontend:** `npm run build` produces `dist/`, which can go on any static host. Add the deployed URL to Supabase's Redirect URLs.
- **Model server:** any VM with ~1 GB free RAM. If the web app is on a different domain, set `ALLOWED_ORIGINS=https://your-site` on the server and set the server URL in the app's Settings.
