"""Run the five locked baseline prompts on the immutable base model."""
import json
import time
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "base"
REVISION = "aa8e72537993ba99e69dfaafa59ed015b17504d1"
PROMPTS = [json.loads(line)["goal"] for line in (ROOT / "evaluations" / "locked_test_goals.jsonl").read_text(encoding="utf-8").splitlines() if line]
SYSTEM = "Return only JSON with goal_analysis, clarifying_questions, requirements, major_components, and tasks. Each task has id, title, description, parent_id, prerequisites, dependencies, difficulty, completion_criteria, implementation_logic, learning_requirements, instructions, and children. Ask concise clarification questions when requirements are materially incomplete."


def main():
    if not torch.cuda.is_available():
        raise SystemExit("Baseline blocked: CUDA GPU unavailable; run on the approved Linux GPU environment.")
    if not all((MODEL / name).is_file() for name in ("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors")):
        raise SystemExit("Baseline blocked: complete pinned model weights are missing; resume scripts/download_model.py first.")
    tokenizer = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(MODEL, torch_dtype="auto", device_map="auto", local_files_only=True)
    results = []
    for prompt in PROMPTS:
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
        encoded = tokenizer.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt").to(model.device)
        start = time.perf_counter()
        output = model.generate(encoded, max_new_tokens=1200, do_sample=False)
        latency = time.perf_counter() - start
        text = tokenizer.decode(output[0, encoded.shape[-1]:], skip_special_tokens=True)
        record = {"goal": prompt, "raw_output": text, "latency_seconds": latency}
        try:
            parsed = json.loads(text)
            record["valid_json"] = True
            record["top_level_fields"] = sorted(parsed.keys())
            record["component_count"] = len(parsed.get("major_components", []))
            record["task_count"] = len(parsed.get("tasks", []))
            titles = [t.get("title", "").strip().casefold() for t in parsed.get("tasks", [])]
            record["duplicate_task_rate"] = 1 - len(set(titles)) / max(1, len(titles))
        except (json.JSONDecodeError, TypeError):
            record["valid_json"] = False
        results.append(record)
    out = ROOT / "evaluations" / "baseline_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"model": "Qwen/Qwen2.5-3B-Instruct", "revision": REVISION, "results": results}, indent=2), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
