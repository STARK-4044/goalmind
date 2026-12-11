"""Shared prompt and plan checks for GoalMind-small."""
import json
import re

SYSTEM = ("You are GoalMind. Turn the user's goal into a JSON plan with keys goal, analysis, "
          "questions and tasks. Each task has id, title, depends_on and done_when.")

TOP_KEYS = {"goal", "analysis", "questions", "tasks"}
TASK_KEYS = {"id", "title", "depends_on", "done_when"}


def chat(goal, plan=None):
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": goal}]
    if plan is not None:
        msgs.append({"role": "assistant", "content": plan})
    return msgs


def check_plan(text, goal=None):
    """Return (plan_or_None, list_of_problems). Empty list means the plan is valid."""
    try:
        plan = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None, ["invalid_json"]
    if not isinstance(plan, dict):
        return None, ["not_an_object"]
    problems = []
    if set(plan) != TOP_KEYS:
        problems.append("wrong_top_keys")
    if goal is not None and plan.get("goal") != goal:
        problems.append("goal_not_echoed")
    if not isinstance(plan.get("questions"), list):
        problems.append("questions_not_list")
    tasks = plan.get("tasks")
    if not isinstance(tasks, list) or len(tasks) < 3:
        return plan, problems + ["too_few_tasks"]
    seen = set()
    for i, t in enumerate(tasks, 1):
        if not isinstance(t, dict) or set(t) != TASK_KEYS:
            problems.append("wrong_task_keys")
            continue
        if t["id"] != f"t{i}":
            problems.append("bad_task_id")
        deps = t["depends_on"]
        if not isinstance(deps, list) or any(d not in seen for d in deps):
            # depending only on earlier tasks guarantees the plan has no cycles
            problems.append("bad_dependency")
        if not t["title"] or not t["done_when"]:
            problems.append("empty_field")
        seen.add(t["id"])
    titles = [t.get("title") for t in tasks if isinstance(t, dict)]
    if len(titles) != len(set(titles)):
        problems.append("duplicate_task")
    return plan, sorted(set(problems))


# ---------------------------------------------------------------------------- format v2
# v2 models answer every message with ONE JSON object:
#   a plan   {"goal", "analysis", "questions", "tasks": [{id, title, depends_on, done_when}]}
#   a reply  {"reply": "..."}   for anything that isn't a goal (questions, code requests, thanks)
# and they see the earlier turns of the chat, so follow-ups like "add a login step" update the plan.
SYSTEM_V2 = ("You are GoalMind, a planning assistant. When the user describes a goal, answer with a JSON plan "
             "with keys goal, analysis, questions and tasks (each task has id, title, depends_on, done_when). "
             "When the user asks to change the plan, answer with the full updated plan. When the user asks how "
             "Python syntax works, explain the logic simply with a short example. For anything else, answer "
             "with JSON {\"reply\": \"...\"} in one to three short sentences.")

MAX_REPLY_CHARS = 1500  # syntax explanations include a short code example


def chat_v2(turns):
    """turns: list of {"role": "user"|"assistant", "content": str}, oldest first."""
    return [{"role": "system", "content": SYSTEM_V2}] + [{"role": t["role"], "content": t["content"]} for t in turns]


def parse_json_object(text):
    """Parse a JSON object, tolerating extra text before or after it."""
    if not isinstance(text, str):
        return None
    # strict=False accepts raw line breaks inside strings, which models often write in code examples
    try:
        obj = json.loads(text, strict=False)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            obj = json.loads(text[start:end + 1], strict=False)
        except json.JSONDecodeError:
            return None
    return obj if isinstance(obj, dict) else None


def repair_plan(raw, goal, min_tasks=3, max_tasks=12):
    """Clean a plan-like dict: user's exact goal, ids t1..tN, dependencies only on earlier
    steps, no empty or duplicate steps. Returns a valid plan dict or None."""
    if not isinstance(raw, dict) or not isinstance(raw.get("tasks"), list):
        return None
    tasks, id_map, seen = [], {}, set()
    for t in raw["tasks"]:
        if not isinstance(t, dict):
            continue
        title = " ".join(str(t.get("title") or "").split())
        if not title or title.lower() in seen:
            continue
        new_id = f"t{len(tasks) + 1}"
        deps = t.get("depends_on") if isinstance(t.get("depends_on"), list) else []
        deps = list(dict.fromkeys(id_map[d] for d in deps if isinstance(d, str) and d in id_map))
        done = " ".join(str(t.get("done_when") or "").split())
        tasks.append({"id": new_id, "title": title, "depends_on": deps, "done_when": done or "Done and checked."})
        if isinstance(t.get("id"), str):
            id_map[t["id"]] = new_id
        seen.add(title.lower())
    if not (min_tasks <= len(tasks) <= max_tasks):
        return None
    qs = raw.get("questions") if isinstance(raw.get("questions"), list) else []
    questions = [" ".join(q.split()) for q in qs if isinstance(q, str) and q.strip()][:3]
    plan = {"goal": goal, "analysis": " ".join(str(raw.get("analysis") or "").split()),
            "questions": questions, "tasks": tasks}
    _, problems = check_plan(json.dumps(plan), goal)
    return plan if not problems else None


def clean_reply(text):
    """Tidy a reply without breaking code: trim each line's trailing spaces and collapse blank-line runs."""
    lines = [ln.rstrip() for ln in str(text).strip().splitlines()]
    out = []
    for ln in lines:
        if ln or (out and out[-1]):
            out.append(ln)
    return "\n".join(out).strip()


def code_blocks(text):
    """Python code inside ``` fences in a reply."""
    return [b.strip() for b in re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, flags=re.S)]


def check_reply(obj):
    """A reply is {"reply": "<short text, optionally with one ```python example```>"} and nothing else."""
    return (isinstance(obj, dict) and set(obj) == {"reply"} and isinstance(obj["reply"], str)
            and 0 < len(obj["reply"].strip()) <= MAX_REPLY_CHARS)


def recover_reply(text):
    """Rescue a {"reply": ...} answer whose JSON is slightly broken: a missing closing '"}' or an unescaped
    quote inside a code example. Small models make both mistakes; the reply text itself is usually fine."""
    m = re.match(r'\s*\{\s*"reply"\s*:\s*"(.*)', text, flags=re.S)
    if not m:
        return None
    body = m.group(1).rstrip()
    body = re.sub(r'"\s*\}\s*$', "", body)  # drop the proper ending if it is there
    body = body.rstrip('"').rstrip()
    body = (body.replace("\\\\", "\x00").replace('\\"', '"').replace("\\n", "\n").replace("\\t", "    ")
            .replace("\x00", "\\"))
    obj = {"reply": clean_reply(body)}
    return obj if check_reply(obj) else None


def classify_output(text, goal):
    """Return ("plan", plan) | ("reply", {"reply": str}) | ("invalid", None) for a v2 model output."""
    obj = parse_json_object(text)
    if obj is None:
        rescued = recover_reply(text)
        return ("reply", rescued) if rescued else ("invalid", None)
    if "reply" in obj and "tasks" not in obj:
        return ("reply", {"reply": clean_reply(obj["reply"])}) if check_reply(obj) else ("invalid", None)
    plan = repair_plan(obj, goal)
    return ("plan", plan) if plan else ("invalid", None)
