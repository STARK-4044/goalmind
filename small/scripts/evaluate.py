"""Generate plans for the test goals and score them.

Metrics (reported overall, for seen subjects, and for held-out subjects never seen in training):
  valid_plan    - JSON parses and passes every structural check (keys, ids, no cycles)
  valid_json    - JSON parses
  question_ok   - asks clarifying questions exactly when the reference does
  task_count_ok - same number of tasks as the reference
  title_f1      - overlap of task titles with the reference plan

Usage:
  python scripts/evaluate.py --model outputs/goalmind-small
  python scripts/evaluate.py --model outputs/goalmind-small --base HuggingFaceTB/SmolLM2-135M-Instruct
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, str(Path(__file__).parent))
from common import chat, check_plan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def generate(model_path, goals, batch, max_new):
    tok = AutoTokenizer.from_pretrained(model_path)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(model_path).to(device).eval()
    if device == "cuda":
        model = model.to(torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16)
    outs = []
    for i in range(0, len(goals), batch):
        prompts = [tok.apply_chat_template(chat(g), tokenize=False, add_generation_prompt=True)
                   for g in goals[i:i + batch]]
        enc = tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to(device)
        with torch.no_grad():
            gen = model.generate(**enc, max_new_tokens=max_new, do_sample=False,
                                 pad_token_id=tok.pad_token_id)
        for row in gen[:, enc["input_ids"].shape[1]:]:
            outs.append(tok.decode(row, skip_special_tokens=True).strip())
        print(f"  generated {min(i + batch, len(goals))}/{len(goals)}", flush=True)
    return outs


def score(rows, outputs):
    groups = defaultdict(lambda: defaultdict(float))
    details = []
    for r, out in zip(rows, outputs):
        goal = r["messages"][0]["content"]
        ref = json.loads(r["messages"][1]["content"])
        plan, problems = check_plan(out, goal)
        m = {"valid_json": plan is not None, "valid_plan": plan is not None and not problems}
        if plan and isinstance(plan.get("tasks"), list):
            pred_titles = {t.get("title") for t in plan["tasks"] if isinstance(t, dict)}
            ref_titles = {t["title"] for t in ref["tasks"]}
            hit = len(pred_titles & ref_titles)
            prec, rec = hit / max(1, len(pred_titles)), hit / len(ref_titles)
            m["title_f1"] = 0 if hit == 0 else 2 * prec * rec / (prec + rec)
            m["task_count_ok"] = len(plan["tasks"]) == len(ref["tasks"])
            m["question_ok"] = bool(plan.get("questions")) == bool(ref["questions"])
        else:
            m.update(title_f1=0, task_count_ok=False, question_ok=False)
        for g in ("all", r.get("split_note", "all")):
            groups[g]["n"] += 1
            for k, v in m.items():
                groups[g][k] += float(v)
        details.append({"goal": goal, "category": r["category"], "subset": r.get("split_note"),
                        "problems": problems, **m, "output": out})
    table = {g: {k: (v if k == "n" else round(100 * v / d["n"], 1)) for k, v in d.items()}
             for g, d in groups.items()}
    return table, details


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(ROOT / "outputs" / "goalmind-small"))
    ap.add_argument("--base", default=None, help="also score the untrained base model for comparison")
    ap.add_argument("--base-limit", type=int, default=20)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--max-new", type=int, default=600)
    ap.add_argument("--out", default=str(ROOT / "outputs" / "eval"))
    args = ap.parse_args()

    rows = [json.loads(line) for line in open(ROOT / "data" / "test.jsonl", encoding="utf-8")]
    rows = rows[:args.limit] if args.limit else rows
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    runs = [("fine-tuned", args.model, rows)]
    if args.base:
        # spread the base sample across seen and held-out subjects
        step = max(1, len(rows) // args.base_limit)
        runs.append(("base", args.base, rows[::step][:args.base_limit]))

    report = ["# GoalMind-small evaluation", ""]
    for name, path, subset in runs:
        print(f"Evaluating {name}: {path} on {len(subset)} goals")
        outputs = generate(path, [r["messages"][0]["content"] for r in subset], args.batch, args.max_new)
        table, details = score(subset, outputs)
        with open(out_dir / f"{name}_outputs.jsonl", "w", encoding="utf-8") as f:
            for d in details:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
        report += [f"## {name} (`{path}`)", "",
                   "| subset | n | valid plan % | valid JSON % | right questions % | right task count % | title F1 % |",
                   "|---|---|---|---|---|---|---|"]
        for g in ("all", "seen_subject", "held_out_subject"):
            if g in table:
                t = table[g]
                report.append(f"| {g} | {int(t['n'])} | {t['valid_plan']} | {t['valid_json']} | "
                              f"{t['question_ok']} | {t['task_count_ok']} | {t['title_f1']} |")
        report += ["", "### Sample outputs", ""]
        for d in [x for x in details if x["subset"] == "held_out_subject"][:3] + details[:2]:
            report += [f"**Goal:** {d['goal']}  ", f"problems: {d['problems'] or 'none'}", "",
                       "```json", d["output"][:2000], "```", ""]
        print(json.dumps(table, indent=1))
    (out_dir / "EVAL_REPORT.md").write_text("\n".join(report), encoding="utf-8")
    print(f"Report written to {out_dir / 'EVAL_REPORT.md'}")


if __name__ == "__main__":
    main()
