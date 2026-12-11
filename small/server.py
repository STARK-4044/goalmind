"""GoalMind-small API: serves the fine-tuned 135M model on CPU for signed-in Supabase users.

Run (from the small/ folder):
  pip install -r requirements-server.txt
  set SUPABASE_URL=https://<project>.supabase.co          (PowerShell: $env:SUPABASE_URL="...")
  set SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
  uvicorn server:app --host 127.0.0.1 --port 8000

Endpoints:
  GET  /health                 -> model and auth status (no login needed)
  POST /api/goal/decompose     -> {"goal": "...", "skill_level": "beginner"}  (needs Authorization: Bearer <supabase access token>)
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from common import chat, chat_v2, classify_output, parse_json_object, repair_plan  # noqa: E402

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
MODEL_DIR = Path(os.getenv("GOALMIND_MODEL", ROOT / "outputs" / "goalmind-small"))
# Only needed when the web app is served from a different origin than this API (e.g. in production)
ALLOWED_ORIGINS = [o for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o]
REQUESTS_PER_MINUTE = int(os.getenv("GOALMIND_RATE_LIMIT", "20"))

STATE: dict = {"model": None, "tokenizer": None, "load_seconds": None, "format": 1}
_generate_lock = threading.Lock()  # one generation at a time keeps CPU memory and latency predictable
_requests: dict[str, deque] = defaultdict(deque)


# ------------------------------------------------------------------ model
def load_model():
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    started = time.time()
    torch.set_num_threads(max(1, (os.cpu_count() or 2)))
    tok = AutoTokenizer.from_pretrained(MODEL_DIR)
    model = AutoModelForCausalLM.from_pretrained(MODEL_DIR).eval()  # float32 on CPU: fast and accurate for 135M
    load_known_words(tok)
    fmt_file = MODEL_DIR / "goalmind_format.json"
    fmt = json.loads(fmt_file.read_text())["format"] if fmt_file.exists() else 1
    STATE.update(model=model, tokenizer=tok, load_seconds=round(time.time() - started, 1), format=fmt)


def generate(messages: list[dict]) -> str:
    import torch

    tok, model = STATE["tokenizer"], STATE["model"]
    prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    enc = tok(prompt, return_tensors="pt", add_special_tokens=False)
    with _generate_lock, torch.inference_mode():
        out = model.generate(**enc, max_new_tokens=900, do_sample=False, pad_token_id=tok.eos_token_id)
    return tok.decode(out[0, enc["input_ids"].shape[1]:], skip_special_tokens=True).strip()


# ------------------------------------------------------------------ auth
_jwks_client = jwt.PyJWKClient(f"{SUPABASE_URL}/auth/v1/.well-known/jwks.json", cache_keys=True, lifespan=600) \
    if SUPABASE_URL else None
_user_cache: dict[str, tuple[float, str]] = {}


def _verify_with_auth_server(token: str) -> str:
    """Fallback for projects that still sign tokens with a shared secret (HS256): ask Supabase Auth."""
    cached = _user_cache.get(token)
    if cached and cached[0] > time.time():
        return cached[1]
    req = urllib.request.Request(f"{SUPABASE_URL}/auth/v1/user",
                                 headers={"Authorization": f"Bearer {token}", "apikey": SUPABASE_KEY})
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            user_id = json.load(res)["id"]
    except urllib.error.HTTPError as exc:
        raise HTTPException(401, "Session expired or invalid. Sign in again.") from exc
    except (urllib.error.URLError, TimeoutError, KeyError) as exc:
        raise HTTPException(503, "Couldn't reach Supabase to check your session.") from exc
    _user_cache[token] = (time.time() + 60, user_id)
    return user_id


def current_user(authorization: str | None = Header(default=None)) -> str:
    if not SUPABASE_URL:
        raise HTTPException(500, "Server is missing SUPABASE_URL.")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in required.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        alg = jwt.get_unverified_header(token).get("alg")
    except jwt.InvalidTokenError as exc:
        raise HTTPException(401, "Session expired or invalid. Sign in again.") from exc

    if alg == "HS256":
        user_id = _verify_with_auth_server(token)
    else:
        try:
            key = _jwks_client.get_signing_key_from_jwt(token)
            claims = jwt.decode(token, key.key, algorithms=["ES256", "RS256", "EdDSA"],
                                issuer=f"{SUPABASE_URL}/auth/v1", audience="authenticated",
                                options={"require": ["exp", "sub", "iss"]})
        except jwt.PyJWKClientConnectionError as exc:
            raise HTTPException(503, "Couldn't reach Supabase to check your session.") from exc
        except (jwt.InvalidTokenError, jwt.PyJWKClientError) as exc:
            raise HTTPException(401, "Session expired or invalid. Sign in again.") from exc
        if claims.get("role") != "authenticated":
            raise HTTPException(401, "Sign in required.")
        user_id = claims["sub"]

    now, bucket = time.monotonic(), _requests[user_id]
    while bucket and now - bucket[0] > 60:
        bucket.popleft()
    if len(bucket) >= REQUESTS_PER_MINUTE:
        raise HTTPException(429, "Too many requests. Wait a minute and try again.")
    bucket.append(now)
    return user_id


# ------------------------------------------------------------------ app
@asynccontextmanager
async def lifespan(_app: FastAPI):
    load_model()
    yield


app = FastAPI(title="GoalMind-small API", version="1.0.0", lifespan=lifespan)
if ALLOWED_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST"],
                       allow_headers=["Authorization", "Content-Type"])


class Turn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=6000)


class GoalRequest(BaseModel):
    goal: str = Field(min_length=1, max_length=500)  # the user's latest message
    # the previous exchange in this chat (user message + GoalMind's JSON answer); used by v2 models only
    history: list[Turn] = Field(default_factory=list, max_length=2)
    # accepted for compatibility with the web app; the small model wasn't trained on skill levels
    skill_level: str = Field(default="beginner", pattern="^(beginner|intermediate|advanced)$")


@app.get("/health")
def health():
    return {"status": "ok" if STATE["model"] is not None else "loading", "model": MODEL_DIR.name,
            "format": STATE["format"],
            "load_seconds": STATE["load_seconds"], "auth": "supabase" if SUPABASE_URL else "not configured"}


KNOWN_WORDS: set[str] = set()


def load_known_words(tokenizer):
    """Real words: whole-word entries in the model's vocabulary plus every word in the training data."""
    words = {t[1:].lower() for t in tokenizer.get_vocab() if t.startswith("\u0120") and t[1:].isalpha()}
    path = ROOT / "data" / "train.jsonl"
    if path.exists():
        for line in path.open(encoding="utf-8"):
            for m in json.loads(line)["messages"]:
                words.update(re.findall(r"[a-z]+", m["content"].lower()))
    KNOWN_WORDS.update(words)


def looks_garbled(plan: dict, goal: str) -> bool:
    """Catch invented words (e.g. "Defineomegranate") the model produces for goals far from its training data:
    a long word in a step title that is neither in the user's goal nor anywhere in the training data."""
    if not KNOWN_WORDS:
        return False
    allowed = KNOWN_WORDS | set(re.findall(r"[a-z]+", goal.lower()))
    title_words = re.findall(r"[a-z]+", " ".join(t["title"] for t in plan["tasks"]).lower())
    return any(len(w) >= 12 and w not in allowed for w in title_words)


@app.post("/api/goal/decompose")
def decompose(body: GoalRequest, _user: str = Depends(current_user)):
    """Returns {"type": "plan", "plan": {...}} or {"type": "reply", "reply": "..."}."""
    message = " ".join(body.goal.split())
    started = time.time()

    if STATE["format"] == 2:
        history = [{"role": t.role, "content": t.content} for t in body.history]
        # a follow-up keeps the plan's original goal; a fresh message is its own goal
        goal = history[0]["content"] if history and history[0]["role"] == "user" else message
        text = generate(chat_v2(history + [{"role": "user", "content": message}]))
        kind, obj = classify_output(text, goal)
        if kind == "reply":
            return {"type": "reply", "reply": obj["reply"], "seconds": round(time.time() - started, 2)}
        plan = obj if kind == "plan" else None
    else:
        if len(message) < 3:
            raise HTTPException(422, "Goals must be between 3 and 500 characters.")
        goal, text = message, generate(chat(message))
        plan = repair_plan(parse_json_object(text), goal)

    if plan is None or looks_garbled(plan, goal):
        print(f"[goalmind] unusable output for {message!r}: {text[:300]!r}", flush=True)
        raise HTTPException(502, "Model returned malformed JSON")
    return {"type": "plan", "plan": plan, "seconds": round(time.time() - started, 2)}
