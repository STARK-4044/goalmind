"""Shared prompt and plan checks for GoalMind-small."""
import json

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
