"""Full fine-tune of a small chat model (default SmolLM2-135M-Instruct) on goal -> plan data.

Loss is computed on the assistant's plan only, not on the system prompt or the goal.

Usage:
  python scripts/train.py                       # defaults, for a 24 GB GPU
  python scripts/train.py --epochs 1 --limit 50 # quick smoke test
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import torch
from transformers import (AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments,
                          set_seed)

sys.path.insert(0, str(Path(__file__).parent))
from common import chat, chat_v2  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


DATA_DIR = ROOT / "data"
FORMAT = 1


def load(split, limit=None):
    rows = [json.loads(line) for line in open(DATA_DIR / f"{split}.jsonl", encoding="utf-8")]
    return rows[:limit] if limit else rows


def encode(tok, row, max_len):
    """Tokenize one example; only the final assistant message is trained on.
    Returns None when the example is longer than max_len (skipped rather than cut off)."""
    turns = row["messages"]
    if FORMAT == 2:
        prompt_msgs, full_msgs = chat_v2(turns[:-1]), chat_v2(turns)
    else:
        prompt_msgs, full_msgs = chat(turns[0]["content"]), chat(turns[0]["content"], turns[1]["content"])
    prompt = tok.apply_chat_template(prompt_msgs, tokenize=False, add_generation_prompt=True)
    full = tok.apply_chat_template(full_msgs, tokenize=False)
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    f_ids = tok(full, add_special_tokens=False)["input_ids"]
    if f_ids[:len(p_ids)] != p_ids:
        raise ValueError("Chat template does not extend the prompt; cannot mask the prompt tokens")
    if len(f_ids) > max_len:
        return None
    labels = [-100] * len(p_ids) + f_ids[len(p_ids):]
    return {"input_ids": f_ids, "labels": labels}


class Collator:
    def __init__(self, pad_id):
        self.pad_id = pad_id

    def __call__(self, batch):
        n = max(len(b["input_ids"]) for b in batch)
        ids = torch.full((len(batch), n), self.pad_id, dtype=torch.long)
        labels = torch.full((len(batch), n), -100, dtype=torch.long)
        mask = torch.zeros((len(batch), n), dtype=torch.long)
        for i, b in enumerate(batch):
            k = len(b["input_ids"])
            ids[i, :k] = torch.tensor(b["input_ids"])
            labels[i, :k] = torch.tensor(b["labels"])
            mask[i, :k] = 1
        return {"input_ids": ids, "labels": labels, "attention_mask": mask}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="HuggingFaceTB/SmolLM2-135M-Instruct")
    ap.add_argument("--out", default=str(ROOT / "outputs" / "goalmind-small"))
    ap.add_argument("--epochs", type=float, default=3)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--batch", type=int, default=16, help="examples per step on the GPU")
    ap.add_argument("--grad-accum", type=int, default=1,
                    help="add up this many steps before each update (effective batch = batch x grad-accum)")
    ap.add_argument("--max-len", type=int, default=768)
    ap.add_argument("--limit", type=int, default=None, help="use only the first N train/val rows")
    ap.add_argument("--seed", type=int, default=33)
    ap.add_argument("--data", default=str(ROOT / "data"), help="folder with train/validation .jsonl")
    ap.add_argument("--format", type=int, default=1, choices=[1, 2],
                    help="1 = goal->plan (data/), 2 = plans, replies and follow-ups (data_v2/)")
    args = ap.parse_args()
    global DATA_DIR, FORMAT
    DATA_DIR, FORMAT = Path(args.data), args.format
    set_seed(args.seed)

    tok = AutoTokenizer.from_pretrained(args.model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(args.model)

    train_rows, val_rows = load("train", args.limit), load("validation", args.limit and max(4, args.limit // 5))
    train = [x for x in (encode(tok, r, args.max_len) for r in train_rows) if x]
    val = [x for x in (encode(tok, r, args.max_len) for r in val_rows) if x]
    skipped = len(train_rows) - len(train) + len(val_rows) - len(val)
    lengths = sorted(len(x["input_ids"]) for x in train)
    print(f"train {len(train)} / val {len(val)} examples; tokens median {lengths[len(lengths) // 2]}, "
          f"max {lengths[-1]}; skipped as too long (> {args.max_len}): {skipped}")

    cuda = torch.cuda.is_available()
    bf16 = cuda and torch.cuda.is_bf16_supported()
    steps_per_epoch = math.ceil(len(train) / (args.batch * args.grad_accum))
    targs = TrainingArguments(
        output_dir=str(Path(args.out) / "checkpoints"),
        num_train_epochs=args.epochs, learning_rate=args.lr, lr_scheduler_type="cosine",
        warmup_steps=max(1, int(0.03 * steps_per_epoch * args.epochs)), weight_decay=0.01,
        per_device_train_batch_size=args.batch, per_device_eval_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum,
        eval_strategy="steps", save_strategy="steps",
        eval_steps=max(1, steps_per_epoch // 2), save_steps=max(1, steps_per_epoch // 2),
        save_total_limit=1, load_best_model_at_end=True, metric_for_best_model="eval_loss",
        greater_is_better=False, logging_steps=10, bf16=bf16, fp16=cuda and not bf16,
        dataloader_num_workers=2 if cuda else 0, report_to="none", seed=args.seed,
        use_cpu=not cuda,
    )
    trainer = Trainer(model=model, args=targs, train_dataset=train, eval_dataset=val,
                      data_collator=Collator(tok.pad_token_id))
    started = time.time()
    trainer.train()
    minutes = (time.time() - started) / 60
    trainer.save_model(args.out)
    tok.save_pretrained(args.out)
    # tells server.py which prompt format this model was trained with
    (Path(args.out) / "goalmind_format.json").write_text(
        json.dumps({"format": FORMAT, "history": FORMAT == 2, "base_model": args.model}), encoding="utf-8")

    meta = {
        "base_model": args.model, "epochs": args.epochs, "lr": args.lr, "batch": args.batch,
        "grad_accum": args.grad_accum,
        "max_len": args.max_len, "train_examples": len(train), "val_examples": len(val),
        "train_minutes": round(minutes, 1),
        "best_eval_loss": trainer.state.best_metric,
        "gpu": torch.cuda.get_device_name(0) if cuda else "cpu",
        "peak_gpu_mem_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2) if cuda else None,
        "log_history": trainer.state.log_history,
    }
    (Path(args.out) / "train_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Saved model to {args.out} after {minutes:.1f} min; best eval loss {trainer.state.best_metric}")


if __name__ == "__main__":
    main()
