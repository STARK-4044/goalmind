"""Try the trained model on your own goal.

Usage: python scripts/predict.py "Build a recipe manager web app with shopping list"
"""
import json
import os
import sys
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, str(Path(__file__).parent))
from common import chat, check_plan  # noqa: E402

MODEL = os.environ.get("GOALMIND_MODEL", str(Path(__file__).resolve().parents[1] / "outputs" / "goalmind-small"))


def main():
    goal = " ".join(sys.argv[1:]) or input("Goal: ")
    tok = AutoTokenizer.from_pretrained(MODEL)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(MODEL).to(device).eval()
    prompt = tok.apply_chat_template(chat(goal), tokenize=False, add_generation_prompt=True)
    enc = tok(prompt, return_tensors="pt", add_special_tokens=False).to(device)
    with torch.no_grad():
        gen = model.generate(**enc, max_new_tokens=600, do_sample=False, pad_token_id=tok.eos_token_id)
    text = tok.decode(gen[0, enc["input_ids"].shape[1]:], skip_special_tokens=True).strip()
    plan, problems = check_plan(text, goal)
    print(json.dumps(plan, indent=2, ensure_ascii=False) if plan else text)
    print("\nchecks:", "passed" if not problems else ", ".join(problems))


if __name__ == "__main__":
    main()
