# GoalMind web

Login screen and a ChatGPT-style chat for GoalMind, built with **HeroUI v3** (React 19, Tailwind CSS v4, Vite).

![A goal turned into ordered steps](../docs/screenshots/plan-light.png)

| Sign in | New chat |
| --- | --- |
| ![Sign-in screen](../docs/screenshots/login.png) | ![Empty chat with suggested goals](../docs/screenshots/new-chat.png) |

| Dark theme | Mobile |
| --- | --- |
| ![Plan in dark theme](../docs/screenshots/plan-dark.png) | <img src="../docs/screenshots/mobile.png" alt="Plan on a phone-sized screen" width="260"> |

## Run it

```bash
cd frontend
npm install
npm run dev
```

Open the URL Vite prints (usually http://localhost:5173).

**Demo mode** is on by default, so the chat works without the backend and every reply is labelled as a demo. To use the real model:

1. Start the backend from the project folder: `uvicorn backend.main:app --host 127.0.0.1 --port 8000` (with `GOALMIND_API_KEY` etc. set as in `API_DOCUMENTATION.md`).
2. In the app: account menu (bottom left) → **Settings** → turn off **Demo mode**, paste your API key, Save.

The backend has no CORS headers, so the browser doesn't call it directly. Vite forwards `/api` to `http://127.0.0.1:8000`. To point it somewhere else: `GOALMIND_BACKEND=http://host:port npm run dev`.

## What's where

| File | Purpose |
|---|---|
| `src/components/LoginScreen.tsx` | Sign in / create account card with validation |
| `src/components/ChatScreen.tsx` | Layout: sidebar, header, empty state with suggestions, chat thread |
| `src/components/Sidebar.tsx` | New chat, history grouped by date, per-chat delete, account menu (theme, settings, log out) |
| `src/components/MessageList.tsx` | Message bubbles, loading state, error with Retry |
| `src/components/PlanView.tsx` | Renders a plan: analysis, questions, numbered steps with "after" links, copy as Markdown |
| `src/components/Composer.tsx` | Auto-growing input; Enter sends, Shift+Enter adds a new line, Stop while waiting |
| `src/components/SettingsModal.tsx` | Demo mode, server URL, API key, skill level |
| `src/lib/api.ts` | Calls `POST /api/goal/decompose`; accepts both the 3B format (UUID ids, nested subtasks) and the small-model format |
| `src/lib/demo.ts` | Offline sample replies for demo mode |

## Things to replace before real users

- **Login is local only.** The backend has no user accounts, so `authenticate()` in `LoginScreen.tsx` accepts any email and a password of 8+ characters and stores the user in this browser. Swap it for a real auth API.
- **Chats, settings and the API key are kept in `localStorage`** in this browser. Fine for development; for production, keep the API key on a server and not in the browser.
- **The bundle is ~560 KB of JS** (HeroUI plus React Aria). Fine for now; split it with `import()` later if load time matters.
