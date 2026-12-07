"""Evaluate base or adapter on the same fixed, held-out goal prompts as baseline.py."""
import argparse
import json
import time
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "base"
PROMPTS = [json.loads(line)["goal"] for line in (ROOT / "evaluations" / "locked_test_goals.jsonl").read_text(encoding="utf-8").splitlines() if line]
SYSTEM = "Return only JSON with goal_analysis, clarifying_questions, requirements, major_components, and tasks. Each task has id, title, description, parent_id, prerequisites, dependencies, difficulty, completion_criteria, implementation_logic, learning_requirements, instructions, and children. Ask concise clarification questions when requirements are materially incomplete."
REQUIRED = {"goal_analysis", "clarifying_questions", "requirements", "major_components", "tasks"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise SystemExit("Evaluation blocked: CUDA GPU unavailable")
    if not all((MODEL / name).is_file() for name in ("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors")):
        raise SystemExit("Evaluation blocked: pinned base weights are incomplete")
    tokenizer = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(MODEL, torch_dtype="auto", device_map="auto", local_files_only=True)
    if args.adapter:
        model = PeftModel.from_pretrained(model, args.adapter)
    rows = []
    for prompt in PROMPTS:
        inputs = tokenizer.apply_chat_template([{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                                                add_generation_prompt=True, return_tensors="pt").to(model.device)
        start = time.perf_counter()
        with torch.inference_mode():
            generated = model.generate(inputs, max_new_tokens=1200, do_sample=False)
        latency = time.perf_counter() - start
        raw = tokenizer.decode(generated[0, inputs.shape[-1]:], skip_special_tokens=True)
        row = {"goal": prompt, "raw_output": raw, "latency_seconds": latency, "human_review": None}
        try:
            plan = json.loads(raw)
            tasks = plan.get("tasks", [])
            titles = [t.get("title", "").strip().casefold() for t in tasks]
            row.update({"valid_json": True, "required_fields_present": REQUIRED <= plan.keys(),
                        "component_count": len(plan.get("major_components", [])), "task_count": len(tasks),
                        "duplicate_task_rate": 1 - len(set(titles)) / max(1, len(titles))})
        except (json.JSONDecodeError, TypeError):
            row.update({"valid_json": False, "required_fields_present": False, "component_count": 0, "task_count": 0, "duplicate_task_rate": None})
        rows.append(row)
    report = {"model": "Qwen/Qwen2.5-3B-Instruct", "revision": "aa8e72537993ba99e69dfaafa59ed015b17504d1",
              "adapter": str(args.adapter) if args.adapter else None, "gpu": torch.cuda.get_device_name(0),
              "peak_gpu_memory_bytes": torch.cuda.max_memory_allocated(), "results": rows,
              "summary": {"valid_json_percent": 100 * sum(r["valid_json"] for r in rows) / len(rows),
                          "human_semantic_review": "not performed"}}
    destination = args.output or ROOT / "evaluations" / ("adapter_results.json" if args.adapter else "baseline_results.json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    main()
