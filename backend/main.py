"""Authenticated local FastAPI wrapper for a completed GoalMind adapter."""
import json
import hmac
import os
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = Path(os.getenv("GOALMIND_BASE", ROOT / "models" / "base"))
ADAPTER_DIR = os.getenv("GOALMIND_ADAPTER", str(ROOT / "models" / "final"))
API_KEY = os.getenv("GOALMIND_API_KEY", "")
WINDOW_SECONDS, REQUESTS_PER_WINDOW = 60, 30
SYSTEM = "You are GoalMind, a goal decomposition assistant. Return one JSON object with goal_analysis, clarifying_questions, requirements, major_components, and tasks. Every task has title, description, parent_id, prerequisites, dependencies, difficulty, completion_criteria, implementation_logic, learning_requirements, instructions, and children. Use reasonable hierarchy and ask clarification questions instead of inventing critical requirements."
app = FastAPI(title="GoalMind-3B API", version="0.1.0")
_requests = defaultdict(deque)
_model = _tokenizer = None


class GoalRequest(BaseModel):
    goal: str = Field(min_length=3, max_length=4000)
    skill_level: str = Field(default="beginner", pattern="^(beginner|intermediate|advanced)$")
    plan: dict | None = None

    @field_validator("plan")
    @classmethod
    def limit_plan_size(cls, value):
        if value is not None and len(json.dumps(value)) > 20000:
            raise ValueError("plan must be at most 20,000 characters when serialized")
        return value


class TaskRequest(BaseModel):
    goal: str = Field(min_length=3, max_length=4000)
    task: dict = Field()
    skill_level: str = Field(default="beginner", pattern="^(beginner|intermediate|advanced)$")

    @field_validator("task")
    @classmethod
    def limit_task_size(cls, value):
        if len(json.dumps(value)) > 10000:
            raise ValueError("task must be at most 10,000 characters when serialized")
        return value


async def authenticate(request: Request, x_api_key: str | None = Header(default=None)):
    if not API_KEY or x_api_key is None or not hmac.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="Valid API key required")
    key = request.client.host if request.client else "unknown"
    now, bucket = time.monotonic(), _requests[key]
    while bucket and now - bucket[0] > WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= REQUESTS_PER_WINDOW:
        raise HTTPException(status_code=429, detail="Request limit exceeded")
    bucket.append(now)


def load_model():
    global _model, _tokenizer
    if _model is None:
        if not all((MODEL_DIR / name).is_file() for name in ("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors")) or not (Path(ADAPTER_DIR) / "adapter_config.json").is_file():
            raise HTTPException(status_code=503, detail="Base model or GoalMind adapter is unavailable")
        import torch
        if not torch.cuda.is_available():
            raise HTTPException(status_code=503, detail="CUDA GPU is required by this deployment configuration")
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer
        _tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR, local_files_only=True)
        base = AutoModelForCausalLM.from_pretrained(MODEL_DIR, device_map="auto", torch_dtype="auto", local_files_only=True)
        _model = PeftModel.from_pretrained(base, ADAPTER_DIR)
    return _model, _tokenizer


def normalize_ids(plan: dict, goal: str) -> dict:
    required_plan_fields = {"goal_analysis", "clarifying_questions", "requirements", "major_components", "tasks"}
    if not isinstance(plan, dict) or not required_plan_fields <= plan.keys():
        raise HTTPException(status_code=502, detail="Model response is missing required plan fields")
    tasks = plan.get("tasks")
    if not isinstance(tasks, list):
        raise HTTPException(status_code=502, detail="Model response has no task list")
    old_to_new = {}
    all_tasks = []
    required_task_fields = {"title", "description", "prerequisites", "dependencies", "difficulty",
                            "completion_criteria", "implementation_logic", "learning_requirements", "instructions", "children"}
    def assign(items, parent_path="root"):
        for item in items:
            if not isinstance(item, dict) or not required_task_fields <= item.keys():
                raise HTTPException(status_code=502, detail="Model returned an incomplete task")
            title = item.get("title")
            if not isinstance(title, str) or not title.strip():
                raise HTTPException(status_code=502, detail="Model returned an empty task title")
            title = title.strip()
            old_id = item.get("id")
            path = f"{parent_path}/{title.casefold()}"
            new_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{goal.casefold()}:{path}"))
            if old_id:
                old_to_new[str(old_id)] = new_id
            item["id"], item["parent_id"] = new_id, parent_path if parent_path != "root" else None
            item.setdefault("prerequisites", [])
            item.setdefault("dependencies", [])
            if not isinstance(item["dependencies"], list) or not isinstance(item["prerequisites"], list):
                raise HTTPException(status_code=502, detail="Model returned invalid prerequisite/dependency lists")
            all_tasks.append(item)
            children = item.get("children", [])
            if not isinstance(children, list):
                raise HTTPException(status_code=502, detail="Model returned invalid task children")
            assign(children, new_id)
    assign(tasks)
    def remap(items):
        for item in items:
            item["dependencies"] = [old_to_new.get(str(dep), str(dep)) for dep in item["dependencies"]]
            remap(item.get("children", []))
    remap(tasks)
    known_ids = {item["id"] for item in all_tasks}
    if len(known_ids) != len(all_tasks):
        raise HTTPException(status_code=502, detail="Model returned duplicate task identities")
    by_id = {item["id"]: item for item in all_tasks}
    visiting, visited = set(), set()
    def visit(task_id):
        if task_id in visiting:
            raise HTTPException(status_code=502, detail="Model returned a dependency cycle")
        if task_id not in visited:
            visiting.add(task_id)
            for dependency in by_id[task_id]["dependencies"]:
                if dependency not in known_ids:
                    raise HTTPException(status_code=502, detail="Model referenced an unknown dependency")
                visit(dependency)
            visiting.remove(task_id)
            visited.add(task_id)
    for task_id in known_ids:
        visit(task_id)
    return plan


def generate(prompt: str, goal: str):
    model, tokenizer = load_model()
    import torch
    inputs = tokenizer.apply_chat_template([{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                                          add_generation_prompt=True, return_tensors="pt").to(model.device)
    with torch.inference_mode():
        output = model.generate(inputs, max_new_tokens=1800, do_sample=False)
    raw = tokenizer.decode(output[0, inputs.shape[-1]:], skip_special_tokens=True)
    try:
        plan = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="Model returned malformed JSON") from exc
    return normalize_ids(plan, goal)


@app.get("/health")
def health():
    weights = all((MODEL_DIR / name).is_file() for name in ("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors"))
    adapter = (Path(ADAPTER_DIR) / "adapter_config.json").is_file()
    ready = weights and adapter and _model is not None
    return {"status": "ready" if ready else "blocked", "base_weights": weights, "adapter": adapter, "model_loaded": _model is not None}


@app.post("/api/goal/analyze", dependencies=[__import__("fastapi").Depends(authenticate)])
def analyze(body: GoalRequest):
    return generate(f"Analyze this goal. Focus on intent, assumptions, requirements, and concise clarification questions. Goal: {body.goal}\nSkill level: {body.skill_level}", body.goal)


@app.post("/api/goal/decompose", dependencies=[__import__("fastapi").Depends(authenticate)])
def decompose(body: GoalRequest):
    context = f"Existing plan to update: {json.dumps(body.plan)}\n" if body.plan else ""
    return generate(f"Decompose this goal into actionable tasks. {context}Goal: {body.goal}\nSkill level: {body.skill_level}", body.goal)


@app.post("/api/task/breakdown", dependencies=[__import__("fastapi").Depends(authenticate)])
def breakdown(body: TaskRequest):
    return generate(f"Break down only this task into useful subtasks. Goal: {body.goal}\nTask: {json.dumps(body.task)}\nSkill: {body.skill_level}", body.goal)


@app.post("/api/task/explain", dependencies=[__import__("fastapi").Depends(authenticate)])
def explain(body: TaskRequest):
    return generate(f"Explain the logic, prerequisites, and learning requirements for this task. Goal: {body.goal}\nTask: {json.dumps(body.task)}", body.goal)


@app.post("/api/plan/roadmap", dependencies=[__import__("fastapi").Depends(authenticate)])
def roadmap(body: GoalRequest):
    return generate(f"Create a staged learning and implementation roadmap. Goal: {body.goal}\nSkill: {body.skill_level}", body.goal)


@app.post("/api/plan/next-step", dependencies=[__import__("fastapi").Depends(authenticate)])
def next_step(body: GoalRequest):
    if not body.plan:
        raise HTTPException(status_code=422, detail="A current plan is required")
    return generate(f"Select the next actionable task from this plan; honor dependencies and completed tasks. Goal: {body.goal}\nPlan: {json.dumps(body.plan)}", body.goal)
