"""Evaluate GoalMind models on data_v2/test.jsonl and compare them side by side.

Step 1 (any GPU/CPU): generate and score with simple checks
  python scripts/evaluate_v2.py --models outputs/v2-135m outputs/v2-360m [outputs/goalmind-small]
Step 2 (GPU, optional): ask the teacher model to grade plan quality 1-5
  python scripts/evaluate_v2.py --judge Qwen/Qwen2.5-7B-Instruct --models ...same list...

Models trained with format 1 (the original GoalMind-small) only ever see the latest user message.
Writes outputs/eval_v2/<model>_outputs.jsonl and outputs/eval_v2/EVAL_V2.md
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from code_check import verify_reply  # noqa: E402
from common import chat, chat_v2, classify_output  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "eval_v2"

GROUPS = [("seen_category", "Goals, seen topics"), ("held_out_category", "Goals, unseen topics"),
          ("non_goal", "Not a goal"), ("syntax", "Python syntax question"),
          ("syntax_held_out", "Python syntax, unseen topic"), ("follow_up_plan", "Follow-up: change the plan"),
          ("follow_up_reply", "Follow-up: question / code / thanks")]
PLAN_FOLLOW_UPS = {"add", "remove", "shorter", "deadline", "change_tool", "answer_question"}


def group_of(row):
    s = row["subset"]
    if s.startswith("follow_up:"):
        return "follow_up_plan" if s.split(":", 1)[1] in PLAN_FOLLOW_UPS else "follow_up_reply"
    return s


def model_format(path):
    f = Path(path) / "goalmind_format.json"
    return json.loads(f.read_text())["format"] if f.exists() else 1


def prompts_for(rows, fmt):
    if fmt == 2:
        return [chat_v2(r["messages"][:-1]) for r in rows]
    return [chat(r["messages"][-2]["content"]) for r in rows]  # v1 only sees the last user message


def generate(model_path, conversations, batch, max_new):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(model_path)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(model_path).to(device).eval()
    if device == "cuda":
        model = model.to(torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16)
    outs = []
    for i in range(0, len(conversations), batch):
        prompts = [tok.apply_chat_template(c, tokenize=False, add_generation_prompt=True)
                   for c in conversations[i:i + batch]]
        enc = tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to(device)
        with torch.no_grad():
            gen = model.generate(**enc, max_new_tokens=max_new, do_sample=False, pad_token_id=tok.pad_token_id)
        outs += [tok.decode(r, skip_special_tokens=True).strip() for r in gen[:, enc["input_ids"].shape[1]:]]
        print(f"  {model_path}: {len(outs)}/{len(conversations)}", flush=True)
    del model
    if device == "cuda":
        torch.cuda.empty_cache()
    return outs


def followed_instruction(row, plan):
    """Rough check that a plan-changing follow-up actually changed the plan the right way."""
    kind = row["subset"].split(":", 1)[1]
    before = json.loads(row["messages"][1]["content"])["tasks"]
    after = plan["tasks"]
    if kind == "add":
        return len(after) > len(before)
    if kind in ("remove", "shorter", "deadline"):
        return len(after) < len(before)
    return [t["title"] for t in after] != [t["title"] for t in before]  # change_tool / answer_question


def score(rows, outputs):
    details, sums = [], defaultdict(lambda: defaultdict(float))
    for row, out in zip(rows, outputs):
        g = group_of(row)
        goal = row["messages"][0]["content"]
        expected = row["kind"]
        kind, obj = classify_output(out, goal)
        m = {"right_kind": kind == expected, "valid": kind != "invalid"}
        if expected == "plan" and kind == "plan":
            ref = json.loads(row["messages"][-1]["content"])
            m["task_count_close"] = abs(len(obj["tasks"]) - len(ref["tasks"])) <= 2
            m["questions_match"] = bool(obj["questions"]) == bool(ref["questions"])
            if g == "follow_up_plan":
                m["followed"] = followed_instruction(row, obj)
        if g.startswith("syntax") and kind == "reply":
            has_code, runs, matches = verify_reply(obj["reply"])
            m.update(has_example=has_code, example_runs=runs, output_correct=matches is True)
        for k, v in m.items():
            sums[g][k] += float(v)
        sums[g]["n"] += 1
        details.append({"group": g, "subset": row["subset"], "category": row["category"],
                        "conversation": row["messages"][:-1], "expected": expected, "got": kind,
                        "output": obj if obj else out[:1500], "reference": row["messages"][-1]["content"], **m})
    table = {}
    for g, d in sums.items():
        n = d["n"]
        plan_n = sum(1 for x in details if x["group"] == g and x["expected"] == "plan" and x["got"] == "plan")
        table[g] = {"n": int(n), "right_kind": round(100 * d["right_kind"] / n, 1), "valid": round(100 * d["valid"] / n, 1)}
        for k in ("task_count_close", "questions_match", "followed"):
            if k in d and plan_n:
                table[g][k] = round(100 * d[k] / plan_n, 1)
        for k in ("has_example", "example_runs", "output_correct"):  # share of ALL syntax questions in the group
            if g.startswith("syntax"):
                table[g][k] = round(100 * d.get(k, 0) / n, 1)
    return table, details


JUDGE_RULES = """You grade plans made by a small planning assistant. Score the plan for the user's goal from 1 to 5:
5 = specific to this goal, sensible order, every step actionable with a checkable finish line
4 = good, minor issues
3 = usable but generic or missing an important step
2 = mostly generic, wrong order, or partly off-topic
1 = wrong topic, nonsense, or unusable
Return JSON only: {"score": <1-5>, "reason": "<one short sentence>"}"""


def judge(teacher, model_names, outputs_by_model, rows):
    from vllm import LLM, SamplingParams

    llm = LLM(model=teacher, max_model_len=4096, gpu_memory_utilization=0.9, seed=33)
    params = SamplingParams(temperature=0.0, max_tokens=120)
    idx = [i for i, r in enumerate(rows) if group_of(r) in ("seen_category", "held_out_category")]
    results = {}
    for name in ["teacher (reference)"] + model_names:
        convs = []
        for i in idx:
            goal = rows[i]["messages"][0]["content"]
            if name == "teacher (reference)":
                plan_text = rows[i]["messages"][-1]["content"]
            else:
                d = outputs_by_model[name][i]
                plan_text = json.dumps(d["output"]) if d["got"] == "plan" else None
            convs.append(None if plan_text is None else [
                {"role": "system", "content": JUDGE_RULES},
                {"role": "user", "content": f"Goal: {goal}\nPlan: {plan_text}"}])
        live = [c for c in convs if c]
        texts = iter(o.outputs[0].text for o in llm.chat(live, params, use_tqdm=True)) if live else iter(())
        scores = defaultdict(list)
        for i, c in zip(idx, convs):
            s = 1  # no valid plan counts as unusable
            if c:
                try:
                    s = int(json.loads(next_json(texts))["score"])
                except Exception:  # noqa: BLE001
                    s = 1
            scores[group_of(rows[i])].append(max(1, min(5, s)))
        results[name] = {g: round(sum(v) / len(v), 2) for g, v in scores.items()}
    return results


def next_json(texts):
    t = next(texts)
    start, end = t.find("{"), t.rfind("}")
    return t[start:end + 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--data", default=str(ROOT / "data_v2"))
    ap.add_argument("--judge", default=None, help="teacher model id; grades plans 1-5 using saved outputs")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--max-new", type=int, default=700)
    args = ap.parse_args()

    rows = [json.loads(l) for l in open(Path(args.data) / "test.jsonl", encoding="utf-8")]
    if args.limit:  # take an even share from every group so a quick run still covers all of them
        by_group = defaultdict(list)
        for r in rows:
            by_group[group_of(r)].append(r)
        per = max(1, args.limit // len(by_group))
        rows = [r for g in by_group.values() for r in g[:per]]
    OUT.mkdir(parents=True, exist_ok=True)
    names = [Path(m).name for m in args.models]

    tables, outputs_by_model = {}, {}
    for path, name in zip(args.models, names):
        out_file = OUT / f"{name}_outputs.jsonl"
        if args.judge and out_file.exists():
            details = [json.loads(l) for l in open(out_file, encoding="utf-8")]
            tables[name] = json.loads((OUT / f"{name}_table.json").read_text())
        else:
            fmt = model_format(path)
            print(f"Evaluating {name} (format {fmt}) on {len(rows)} test conversations")
            outs = generate(path, prompts_for(rows, fmt), args.batch, args.max_new)
            tables[name], details = score(rows, outs)
            with open(out_file, "w", encoding="utf-8") as f:
                for d in details:
                    f.write(json.dumps(d, ensure_ascii=False) + "\n")
            (OUT / f"{name}_table.json").write_text(json.dumps(tables[name], indent=1))
        outputs_by_model[name] = details

    judged = judge(args.judge, names, outputs_by_model, rows) if args.judge else None
    if judged:
        (OUT / "judge_scores.json").write_text(json.dumps(judged, indent=1))
    elif (OUT / "judge_scores.json").exists():
        judged = json.loads((OUT / "judge_scores.json").read_text())

    lines = ["# GoalMind v2 evaluation", "", f"Test set: {len(rows)} conversations from `{Path(args.data).name}/test.jsonl`.", ""]
    for key, label in (("right_kind", "Right kind of answer (plan vs reply) %"), ("valid", "Valid output %"),
                       ("followed", "Follow-up instruction followed % (of valid plans)"),
                       ("task_count_close", "Task count within ±2 of reference %"),
                       ("questions_match", "Asks questions when the reference does %"),
                       ("has_example", "Syntax answers that include a code example %"),
                       ("example_runs", "Syntax examples that run without errors %"),
                       ("output_correct", "Syntax examples that print exactly what the answer says %")):
        lines += [f"## {label}", "", "| | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
        for g, glabel in GROUPS:
            vals = [str(tables[n].get(g, {}).get(key, "–")) for n in names]
            if any(v != "–" for v in vals):
                lines.append(f"| {glabel} (n={tables[names[0]].get(g, {}).get('n', 0)}) | " + " | ".join(vals) + " |")
        lines.append("")
    if judged:
        cols = list(judged)
        lines += ["## Plan quality graded by the teacher model (1-5, higher is better)", "",
                  "| | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
        for g, glabel in GROUPS[:2]:
            lines.append(f"| {glabel} | " + " | ".join(str(judged[c].get(g, "–")) for c in cols) + " |")
        lines.append("")
    lines += ["## Sample outputs", ""]
    first = outputs_by_model[names[-1]]
    for g, glabel in GROUPS:
        ex = next((d for d in first if d["group"] == g), None)
        if ex:
            lines += [f"**{glabel}** — last message: {ex['conversation'][-1]['content']}", "",
                      "```json", json.dumps(ex["output"], ensure_ascii=False)[:1200], "```", ""]
    (OUT / "EVAL_V2.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:60]))


if __name__ == "__main__":
    main()
