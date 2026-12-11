"""Build the v2 GoalMind dataset by distillation from an open teacher model (default Qwen2.5-7B-Instruct, Apache-2.0).

Stages (every teacher output is validated; failures are retried once, then dropped):
  1. goals      varied, realistic goals per category x person x writing style
  2. plans      a plan for each goal in the GoalMind JSON format
  3. non-goals  messages that aren't goals + a short polite JSON reply
  4. follow-ups a follow-up to an existing plan + the updated plan or a reply

Output: data_v2/{train,validation,test}.jsonl, data_v2/stats.json, data_v2/samples.md

Usage (GPU):   python distill/generate.py --teacher Qwen/Qwen2.5-7B-Instruct
Usage (test):  python distill/generate.py --mock --scale 0.05
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "distill"))
from code_check import run_snippet, verify_reply  # noqa: E402
from common import check_reply, clean_reply, parse_json_object, repair_plan  # noqa: E402
from seeds import (CATEGORIES, FOLLOW_UP_KINDS, HELD_OUT, NON_GOAL_KINDS, PEOPLE, PLAN_FOLLOW_UPS,  # noqa: E402
                   PYTHON_TOPICS, STYLES, SYNTAX_HELD_OUT, SYNTAX_STYLES)

GENERATOR_VERSION = 4  # bump when the data format or rules change; run_v2_on_gpu.sh rebuilds older data
compact = lambda obj: json.dumps(obj, ensure_ascii=False, separators=(",", ":"))  # noqa: E731

# ------------------------------------------------------------------------------------------ prompts
PLAN_RULES = """You write step-by-step plans for GoalMind, a planning assistant. Output ONE JSON object only, no markdown:
{"goal": "<the goal exactly as given>",
 "analysis": "<one sentence: what matters most for this goal>",
 "questions": ["<only questions whose answer would really change the plan; 0 to 2 of them>"],
 "tasks": [{"id": "t1", "title": "<short imperative step, max 8 words>", "depends_on": [], "done_when": "<one concrete, checkable finish line>"}, ...]}
Rules:
- 4 to 8 tasks, in a sensible order, ids t1, t2, ... in order.
- depends_on lists earlier task ids that must be finished first. Steps that can happen in parallel depend on the same earlier step.
- Be specific to THIS goal (name the real features, topics, tools or places it mentions); avoid generic filler like "research" unless it is truly needed.
- If the goal gives a deadline, budget, tool or place, respect it. If it is missing and matters, ask about it in questions instead of guessing.
- done_when must be observable (a number, a working feature, a finished artefact), not "understand X".
- Plain, simple English. No emojis."""

PLAN_EXAMPLE_GOAL = "i want to make a python calculator that works in the terminal"
PLAN_EXAMPLE = {
    "goal": PLAN_EXAMPLE_GOAL,
    "analysis": "A small command-line program; get the basic operations right before adding extras.",
    "questions": [],
    "tasks": [
        {"id": "t1", "title": "List the operations to support", "depends_on": [],
         "done_when": "Add, subtract, multiply and divide are written down with example inputs."},
        {"id": "t2", "title": "Set up the Python project", "depends_on": [],
         "done_when": "calculator.py runs and prints a welcome message."},
        {"id": "t3", "title": "Read and parse user input", "depends_on": ["t1", "t2"],
         "done_when": "Typing '3 + 4' gives the numbers 3, 4 and the operator +."},
        {"id": "t4", "title": "Implement the four operations", "depends_on": ["t3"],
         "done_when": "All four operations return correct results for the examples."},
        {"id": "t5", "title": "Handle bad input and divide by zero", "depends_on": ["t4"],
         "done_when": "Invalid input shows a clear message instead of crashing."},
        {"id": "t6", "title": "Add a loop until the user quits", "depends_on": ["t5"],
         "done_when": "The program keeps asking until the user types 'q'."},
    ],
}

REPLY_RULES = """GoalMind is a planning assistant: it turns goals into step-by-step plans. It explains how Python syntax
works when asked, but it does NOT write whole programs, answer trivia, do homework, translate, or chat at length. For a message that is not a goal, GoalMind answers with JSON
{"reply": "<1 to 3 short, friendly sentences>"} that politely says what it can do and, when it fits, suggests how to
phrase the request as a goal (for example: 'Want a plan to learn recursion? Try: learn recursion in Python this week').
Greetings get a short greeting and an invitation to share a goal."""


def goals_prompt(category, subtopic, person, style, n):
    return [{"role": "system", "content": "You write realistic example messages for training a planning assistant. "
                                          "Output JSON only."},
            {"role": "user", "content":
                f"Write {n} different goals that {person} might type into a planning app.\n"
                f"Topic: {category}, specifically {subtopic}.\nWriting style: {style}.\n"
                "Each goal must be something achievable that needs several steps. Vary the details "
                "(names of tools, places, numbers, deadlines) and do not repeat sentence openings.\n"
                'Return {"goals": ["...", "..."]}.'}]


def plan_prompt(goal):
    return [{"role": "system", "content": PLAN_RULES},
            {"role": "user", "content": PLAN_EXAMPLE_GOAL},
            {"role": "assistant", "content": compact(PLAN_EXAMPLE)},
            {"role": "user", "content": goal}]


def non_goal_prompt(kind, n):
    return [{"role": "system", "content": REPLY_RULES + "\nOutput JSON only."},
            {"role": "user", "content":
                f"Write {n} different messages a user might send to GoalMind that are {kind}. Vary the wording, length "
                "and style (some lowercase, some with typos). For each, write GoalMind's reply following the rules.\n"
                'Return {"items": [{"message": "...", "reply": "..."}, ...]}.'}]


SYNTAX_RULES = """You write GoalMind's answers to beginner questions about Python syntax. Explain HOW THE LOGIC WORKS in
plain, simple words, then give one tiny example. Answer in EXACTLY this plain-text layout (not JSON, no other text):

QUESTION: <the user's question, one line>
EXPLANATION:
<2 to 4 short sentences: what it is and how Python runs it, step by step, in simple words>
CODE:
```python
<a complete example, 3 to 10 lines, that prints something; no input(), no imports except math or datetime>
```
TIP: <one short tip or common mistake>

Rules: Python 3 only. The example must run on its own exactly as written and print its result with print().
Use single quotes for strings in the example (for example print('hi') and f'{name}'), not double quotes.
Do not write the output; it will be added automatically."""


def syntax_prompt(topic, style):
    question = style.format(t=topic)
    return [{"role": "system", "content": SYNTAX_RULES},
            {"role": "user", "content": f"Topic: {topic}. Write a realistic user question in this style: "
                                        f"\"{question}\" (reword it naturally, any casing or small typos are fine), "
                                        "then GoalMind's answer in the layout above."}]


def parse_syntax_sections(text):
    """Pull QUESTION / EXPLANATION / CODE / TIP out of the teacher's plain-text answer.
    Tolerates markdown bold labels, any label casing, extra blank lines and an extra Output section."""
    t = text.replace("**", "").replace("\r", "").strip()
    q = re.search(r"^\s*(?:#+\s*)?QUESTION\s*:\s*(.+)$", t, flags=re.I | re.M)
    e = re.search(r"^\s*(?:#+\s*)?EXPLANATION\s*:\s*(.*?)(?=^\s*(?:#+\s*)?CODE\s*:)", t, flags=re.I | re.M | re.S)
    c = re.search(r"^\s*(?:#+\s*)?CODE\s*:\s*```(?:python|py)?[ \t]*\n(.*?)```", t, flags=re.I | re.M | re.S)
    if not (q and e and c):
        return None
    tip = re.search(r"^\s*(?:#+\s*)?TIP\s*:\s*(.+)$", t[c.end():], flags=re.I | re.M)
    return q.group(1).strip(), " ".join(e.group(1).split()), c.group(1).rstrip(), tip.group(1).strip() if tip else ""


def follow_up_prompt(goal, plan, kind):
    wants_plan = kind in PLAN_FOLLOW_UPS
    how = ("Then write GoalMind's response: the FULL updated plan in the same JSON format, with the same goal text, "
           "changed only as the message asks." if wants_plan else
           "Then write GoalMind's response as JSON {\"reply\": \"...\"}: 1 to 3 short sentences. "
           + ("Explain the step concretely, as practical advice for this goal." if kind == "explain_step" else
              "Politely say GoalMind makes plans, not code, and point to the step where that work happens."
              if kind == "code" else "Keep it brief and friendly."))
    return [{"role": "system", "content": PLAN_RULES + "\n\n" + REPLY_RULES + "\nOutput JSON only."},
            {"role": "user", "content":
                f"A user asked GoalMind: {goal!r}\nGoalMind answered with this plan:\n{compact(plan)}\n\n"
                f"Write the user's next message, which should {FOLLOW_UP_KINDS[kind]}. Make it short and natural, "
                f"like a chat message.\n{how}\n"
                'Return {"message": "...", "response": {...}}.'}]


# ------------------------------------------------------------------------------------------ teachers
class VLLMTeacher:
    def __init__(self, model, max_model_len=4096, seed=33):
        from vllm import LLM
        self.llm = LLM(model=model, max_model_len=max_model_len, gpu_memory_utilization=0.9, seed=seed)

    def run(self, conversations, temperature, max_tokens):
        from vllm import SamplingParams
        params = SamplingParams(temperature=temperature, top_p=0.95, max_tokens=max_tokens)
        outs = self.llm.chat(conversations, params, use_tqdm=True)
        return [o.outputs[0].text for o in outs]


class MockTeacher:
    """Deterministic stand-in so the pipeline can be tested without a GPU."""

    def __init__(self, seed=33):
        self.rng = random.Random(seed)

    def run(self, conversations, temperature, max_tokens):
        return [self._one(c) for c in conversations]

    def _one(self, conv):
        last = conv[-1]["content"]
        r = self.rng
        if "different goals" in last:
            topic = re.search(r"specifically (.+?)\.", last).group(1)
            n = int(re.search(r"Write (\d+)", last).group(1))
            verbs = ["build", "plan", "start", "learn", "finish", "set up", "organise", "make"]
            return compact({"goals": [f"{r.choice(verbs)} {topic} project number {r.randint(1, 10**6)}" for _ in range(n)]})
        if "different messages a user might send" in last:
            n = int(re.search(r"Write (\d+)", last).group(1))
            return compact({"items": [{"message": f"msg {r.randint(1, 10**6)}",
                                       "reply": "I turn goals into step-by-step plans. Tell me what you want to achieve."}
                                      for _ in range(n)]})
        if last.startswith("Topic: "):
            topic = last[len("Topic: "):].split(".", 1)[0]
            n = r.randint(1, 4)
            if r.random() < 0.1:
                return "Sure! Here is an explanation without the required layout."  # exercise bad_format
            code = f"for i in range({n}):\n    print(i)" if r.random() > 0.1 else "print(1/0)"  # exercise code_fails
            return (f"QUESTION: how does {topic} work {r.randint(1, 10**6)}\nEXPLANATION:\n{topic} lets Python repeat "
                    f"or decide things step by step.\nCODE:\n```python\n{code}\n```\nTIP: Watch the indentation.")
        if "Write the user's next message" in last:
            plan = json.loads(last.split("answered with this plan:\n", 1)[1].split("\n\n", 1)[0])
            if "FULL updated plan" in last:
                plan["tasks"].append({"id": f"t{len(plan['tasks']) + 1}", "title": f"Extra step {r.randint(1, 999)}",
                                      "depends_on": [plan["tasks"][-1]["id"]], "done_when": "It is done."})
                return compact({"message": "add one more step please", "response": plan})
            return compact({"message": "what does step 2 mean?", "response": {"reply": "Step 2 means doing the setup."}})
        if r.random() < 0.05:
            return "Sorry, here is your plan: not json"  # exercise the retry path
        n = r.randint(4, 7)
        return compact({"goal": last, "analysis": "Mock analysis.", "questions": [],
                        "tasks": [{"id": f"t{i + 1}", "title": f"Mock step {i + 1} {r.randint(1, 99)}",
                                   "depends_on": [f"t{i}"] if i else [], "done_when": f"Step {i + 1} works."}
                                  for i in range(n)]})


# ------------------------------------------------------------------------------------------ validation
def normalize(text):
    return re.sub(r"[^a-z0-9 ]+", "", text.lower()).strip()


def good_goal(g):
    return isinstance(g, str) and 3 <= len(g.split()) <= 45 and len(g) <= 300 and "{" not in g


PLAN_REJECTS = Counter()


def plan_problem(plan):
    """Why a plan fails the quality rules (None if it passes). Counted so the log shows what to relax."""
    if not plan:
        return "structure"
    if not (3 <= len(plan["tasks"]) <= 10):
        return "task_count"
    if len(plan["analysis"]) > 320:
        return "analysis_long"
    if len(plan["questions"]) > 3 or any(len(q) > 200 for q in plan["questions"]):
        return "questions"
    if any(len(t["title"]) > 90 for t in plan["tasks"]):
        return "title_long"
    if any(not 8 <= len(t["done_when"]) <= 260 for t in plan["tasks"]):
        return "done_when_length"
    if len(compact(plan)) > 2800:  # ~750 tokens: keeps follow-up chats under the 1536-token training limit
        return "plan_too_long"
    return None


def good_plan(plan):
    problem = plan_problem(plan)
    if problem:
        PLAN_REJECTS[problem] += 1
    return problem is None


def near_duplicates(goals, threshold=0.8):
    """Drop goals whose word set overlaps an earlier goal's by >= threshold (Jaccard)."""
    kept, sets = [], []
    for g in goals:
        words = set(normalize(g).split())
        if any(len(words & s) / max(1, len(words | s)) >= threshold for s in sets):
            continue
        kept.append(g)
        sets.append(words)
    return kept


def run_with_retry(teacher, prompts, parse, temperature, max_tokens, stats, name):
    """Run prompts; re-run the failures once. parse(i, text) returns a result or None."""
    results = [None] * len(prompts)
    todo = list(range(len(prompts)))
    for attempt in (1, 2):
        if not todo:
            break
        t0 = time.time()
        outs = teacher.run([prompts[i] for i in todo], temperature, max_tokens)
        failed = []
        for i, text in zip(todo, outs):
            res = parse(i, text)
            if res is None:
                failed.append(i)
                if len(stats["rejected_examples"][name]) < 15:
                    stats["rejected_examples"][name].append(text[:400])
            else:
                results[i] = res
        print(f"[{name}] attempt {attempt}: {len(todo) - len(failed)}/{len(todo)} ok in {time.time() - t0:.0f}s", flush=True)
        todo = failed
    stats["stages"][name] = {"requested": len(prompts), "ok": sum(r is not None for r in results)}
    return results


# ------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--mock", action="store_true", help="use the built-in mock teacher (no GPU)")
    ap.add_argument("--scale", type=float, default=1.0, help="multiply all counts (0.05 for a quick test)")
    ap.add_argument("--goals-per-request", type=int, default=6)
    ap.add_argument("--out", default=str(ROOT / "data_v2"))
    ap.add_argument("--seed", type=int, default=33)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    S = lambda n: max(2, int(n * args.scale))  # noqa: E731
    stats = {"teacher": "mock" if args.mock else args.teacher, "stages": {}, "rejected_examples": defaultdict(list)}
    teacher = MockTeacher(args.seed) if args.mock else VLLMTeacher(args.teacher, seed=args.seed)
    started = time.time()

    # 1. goals ---------------------------------------------------------------------------------
    combos = []
    for cat, subs in CATEGORIES.items():
        reps = S(14) if cat in HELD_OUT else S(75)  # held-out categories only need enough for the test set
        for _ in range(reps):
            combos.append((cat, rng.choice(subs), rng.choice(PEOPLE), rng.choice(STYLES)))
    prompts = [goals_prompt(c, s, p, st, args.goals_per_request) for c, s, p, st in combos]

    def parse_goals(i, text):
        obj = parse_json_object(text)
        goals = obj.get("goals") if obj else None
        if not isinstance(goals, list):
            return None
        goals = [" ".join(g.split()) for g in goals if good_goal(g)]
        return goals or None

    raw = run_with_retry(teacher, prompts, parse_goals, 1.0, 600, stats, "goals")
    by_cat = defaultdict(list)
    seen = set()
    for (cat, *_), goals in zip(combos, raw):
        for g in goals or []:
            key = normalize(g)
            if key and key not in seen:
                seen.add(key)
                by_cat[cat].append(g)
    for cat in by_cat:
        by_cat[cat] = near_duplicates(by_cat[cat])
    stats["goals_after_dedupe"] = {c: len(v) for c, v in by_cat.items()}

    # 2. plans ---------------------------------------------------------------------------------
    goal_list = [(cat, g) for cat, gs in by_cat.items() for g in gs]

    def parse_plan(i, text):
        goal = goal_list[i][1]
        raw = parse_json_object(text)
        if raw is None:
            PLAN_REJECTS["not_json"] += 1
            return None
        plan = repair_plan(raw, goal, min_tasks=3, max_tasks=10)
        return plan if good_plan(plan) else None

    plans = run_with_retry(teacher, [plan_prompt(g) for _, g in goal_list], parse_plan, 0.6, 1000, stats, "plans")
    planned = [(cat, g, p) for (cat, g), p in zip(goal_list, plans) if p]
    stats["plan_reject_reasons"] = dict(PLAN_REJECTS)
    print("[plans] reject reasons:", dict(PLAN_REJECTS), flush=True)

    # 3. non-goals -----------------------------------------------------------------------------
    ng_combos = [k for k in NON_GOAL_KINDS for _ in range(S(25))]

    def parse_items(i, text):
        obj = parse_json_object(text)
        items = obj.get("items") if obj else None
        if not isinstance(items, list):
            return None
        good = [(" ".join(str(it["message"]).split()), {"reply": clean_reply(it["reply"])}) for it in items
                if isinstance(it, dict) and isinstance(it.get("message"), str) and it["message"].strip()
                and len(it["message"]) <= 300 and check_reply({"reply": it.get("reply")})]
        return good or None

    ng_raw = run_with_retry(teacher, [non_goal_prompt(k, 6) for k in ng_combos], parse_items, 1.0, 900, stats, "non_goals")
    non_goals, ng_seen = [], set()
    for kind, items in zip(ng_combos, ng_raw):
        for msg, reply in items or []:
            if normalize(msg) not in ng_seen and normalize(msg) not in seen:
                ng_seen.add(normalize(msg))
                non_goals.append((kind, msg, reply))

    # split goals now: test goals (and their follow-ups) never appear in training
    rng.shuffle(planned)
    held = [x for x in planned if x[0] in HELD_OUT]
    seen_plans = [x for x in planned if x[0] not in HELD_OUT]
    n_test_seen, n_val = S(150), S(300)
    test_seen, val_plans, train_plans = seen_plans[:n_test_seen], seen_plans[n_test_seen:n_test_seen + n_val], \
        seen_plans[n_test_seen + n_val:]

    # 3b. Python syntax explanations; every example is run and must print what the reply claims ----
    syn_jobs = [(t, rng.choice(SYNTAX_STYLES)) for t in PYTHON_TOPICS for _ in range(S(14 if t in SYNTAX_HELD_OUT else 26))]
    code_stats = Counter()

    def parse_syntax(i, text):
        parts = parse_syntax_sections(text)
        if not parts:
            code_stats["bad_format"] += 1
            return None
        question, explanation, code, tip = parts
        msg = " ".join(question.split())
        if not msg or len(msg) > 300 or not 20 <= len(explanation) <= 700:
            code_stats["bad_format"] += 1
            return None
        ok, out = run_snippet(code)
        out = out.rstrip()
        if not ok:
            code_stats["code_fails_or_unsafe"] += 1
            return None
        if not out or len(out.splitlines()) > 12 or len(out) > 400:
            code_stats["no_or_long_output"] += 1
            return None
        # the printed output comes from actually running the code, so it is always correct
        reply = f"{explanation}\n\n```python\n{code}\n```\nOutput:\n```\n{out}\n```"
        if tip and len(tip) <= 200:
            reply += f"\n{tip}"
        if not check_reply({"reply": reply}) or verify_reply(reply)[2] is not True:
            code_stats["too_long"] += 1
            return None
        code_stats["verified"] += 1
        return msg, {"reply": reply}

    syn_raw = run_with_retry(teacher, [syntax_prompt(t, st) for t, st in syn_jobs], parse_syntax, 0.8, 700, stats, "syntax")
    stats["syntax_code_checks"] = dict(code_stats)
    syntax, syn_seen = [], set()
    for (topic, _), res in zip(syn_jobs, syn_raw):
        if res and normalize(res[0]) not in syn_seen:
            syn_seen.add(normalize(res[0]))
            syntax.append((topic, *res))

    # 4. follow-ups ----------------------------------------------------------------------------
    kinds = list(FOLLOW_UP_KINDS)
    fu_jobs = [(*rng.choice(test_seen), rng.choice(kinds), "test") for _ in range(S(120))]
    fu_jobs += [(*rng.choice(train_plans), rng.choice(kinds), "val") for _ in range(S(80))]
    fu_jobs += [(*rng.choice(train_plans), rng.choice(kinds), "train") for _ in range(S(1800))]

    def parse_follow_up(i, text):
        _, goal, _, kind, _ = fu_jobs[i]
        obj = parse_json_object(text)
        if not obj or not isinstance(obj.get("message"), str) or not obj["message"].strip() or len(obj["message"]) > 300:
            return None
        resp = obj.get("response")
        if kind in PLAN_FOLLOW_UPS:
            plan = repair_plan(resp, goal, min_tasks=3, max_tasks=10)
            if not good_plan(plan):
                return None
            before, after = fu_jobs[i][2]["tasks"], plan["tasks"]
            # the teacher must actually do what was asked, or the example would teach the wrong thing
            if kind == "add" and len(after) <= len(before):
                return None
            if kind in ("remove", "shorter", "deadline") and len(after) >= len(before):
                return None
            if [t["title"] for t in after] == [t["title"] for t in before]:
                return None
            return " ".join(obj["message"].split()), plan
        if not check_reply(resp):
            return None
        return " ".join(obj["message"].split()), {"reply": clean_reply(resp["reply"])}

    fu_raw = run_with_retry(teacher, [follow_up_prompt(g, p, k) for _, g, p, k, _ in fu_jobs], parse_follow_up,
                            0.8, 1100, stats, "follow_ups")
    follow_ups = [(cat, g, p, k, split, r[0], r[1]) for (cat, g, p, k, split), r in zip(fu_jobs, fu_raw) if r]

    # 5. assemble and split --------------------------------------------------------------------
    def rec(kind, category, turns, subset):
        return {"kind": kind, "category": category, "subset": subset,
                "messages": [{"role": r, "content": c if isinstance(c, str) else compact(c)} for r, c in turns]}

    rng.shuffle(non_goals)
    pair = lambda c, g, p, subset: rec("plan", c, [("user", g), ("assistant", p)], subset)  # noqa: E731
    test = [pair(c, g, p, "held_out_category") for c, g, p in held[:S(150)]]
    test += [pair(c, g, p, "seen_category") for c, g, p in test_seen]
    val = [pair(c, g, p, "seen_category") for c, g, p in val_plans]
    train = [pair(c, g, p, "seen_category") for c, g, p in train_plans]

    n_ng_test, n_ng_val = S(100), S(60)
    for i, (kind, msg, reply) in enumerate(non_goals):
        r = rec("reply", "non-goal", [("user", msg), ("assistant", reply)], "non_goal")
        (test if i < n_ng_test else val if i < n_ng_test + n_ng_val else train).append(r)

    rng.shuffle(syntax)
    syn_held = [x for x in syntax if x[0] in SYNTAX_HELD_OUT]
    syn_seen_topics = [x for x in syntax if x[0] not in SYNTAX_HELD_OUT]
    n_syn_test, n_syn_val = S(60), S(40)
    syn_rec = lambda t, m, r, sub: rec("reply", f"python: {t}", [("user", m), ("assistant", r)], sub)  # noqa: E731
    test += [syn_rec(t, m, r, "syntax_held_out") for t, m, r in syn_held[:S(40)]]
    test += [syn_rec(t, m, r, "syntax") for t, m, r in syn_seen_topics[:n_syn_test]]
    val += [syn_rec(t, m, r, "syntax") for t, m, r in syn_seen_topics[n_syn_test:n_syn_test + n_syn_val]]
    train += [syn_rec(t, m, r, "syntax") for t, m, r in syn_seen_topics[n_syn_test + n_syn_val:]]

    for cat, g, p, kind, split, msg, resp in follow_ups:
        r = rec("plan" if kind in PLAN_FOLLOW_UPS else "reply", cat,
                [("user", g), ("assistant", p), ("user", msg), ("assistant", resp)], f"follow_up:{kind}")
        {"test": test, "val": val, "train": train}[split].append(r)
    rng.shuffle(train)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train", train), ("validation", val), ("test", test)):
        with open(out / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    for name, rows in (("train", train), ("validation", val), ("test", test)):
        stats[name] = {"total": len(rows), "by_subset": dict(Counter(r["subset"] for r in rows))}
    stats["minutes"] = round((time.time() - started) / 60, 1)
    stats["generator_version"] = GENERATOR_VERSION
    stats["scale"] = args.scale
    (out / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = ["# Sample of generated data", ""]
    for r in rng.sample(train, min(12, len(train))):
        lines += [f"## {r['subset']} / {r['category']}", ""]
        for m in r["messages"]:
            lines += [f"**{m['role']}:** {m['content']}", ""]
    (out / "samples.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({k: stats[k] for k in ("train", "validation", "test", "stages", "syntax_code_checks", "minutes")},
                     indent=1))


if __name__ == "__main__":
    main()
