"""QLoRA SFT entry point. Requires successful GPU/data preflight and reviewed dataset."""
import json
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path

import torch
from datasets import load_dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from trl import SFTConfig, SFTTrainer

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "base"
REVISION = "aa8e72537993ba99e69dfaafa59ed015b17504d1"


def main():
    subprocess.run([sys.executable, str(ROOT / "scripts" / "preflight.py")], check=True)
    if not (MODEL / "model-00001-of-00002.safetensors").is_file() or not (MODEL / "model-00002-of-00002.safetensors").is_file():
        raise SystemExit("Pinned base-model shards are incomplete")
    device = torch.cuda.get_device_properties(0)
    bf16 = torch.cuda.is_bf16_supported()
    compute_dtype = torch.bfloat16 if bf16 else torch.float16
    if not bf16 and device.total_memory < 16 * 1024**3:
        raise SystemExit("FP16 fallback requires at least 16 GiB VRAM for this configuration")
    data = load_dataset("json", data_files={
        split: str(ROOT / "dataset" / f"{split}.jsonl") for split in ("train", "validation")
    })
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=compute_dtype)
    model = AutoModelForCausalLM.from_pretrained(MODEL, revision=REVISION, quantization_config=quant, device_map="auto", local_files_only=True)
    model.config.use_cache = False
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION, local_files_only=True)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    output = ROOT / "experiments" / "qlora-001"
    args = SFTConfig(
        output_dir=str(output), max_length=2048, num_train_epochs=1,
        per_device_train_batch_size=1, per_device_eval_batch_size=1,
        gradient_accumulation_steps=4 if device.total_memory >= 24 * 1024**3 else 8,
        learning_rate=1.5e-4, warmup_ratio=0.04,
        logging_steps=1, eval_strategy="epoch", save_strategy="epoch",
        load_best_model_at_end=True, metric_for_best_model="eval_loss",
        greater_is_better=False, gradient_checkpointing=True,
        optim="paged_adamw_8bit", bf16=bf16, fp16=not bf16,
        seed=33, data_seed=33, report_to="none", skip_memory_metrics=False,
        save_total_limit=2,
    )
    lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
                      target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
    trainer = SFTTrainer(model=model, args=args, train_dataset=data["train"], eval_dataset=data["validation"],
                         processing_class=tokenizer, peft_config=lora)
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    trainer.train(resume_from_checkpoint=True if list(output.glob("checkpoint-*")) else None)
    duration_seconds = time.perf_counter() - started
    trainer.save_model(str(output / "best-adapter"))
    (output / "run_metadata.json").write_text(json.dumps({
        "base_model": "Qwen/Qwen2.5-3B-Instruct", "revision": REVISION,
        "gpu": device.name, "vram_bytes": device.total_memory,
        "precision": "bf16" if bf16 else "fp16", "quantization": "4-bit NF4",
        "seed": 33, "epochs": 1, "dataset_counts": {k: len(v) for k, v in data.items()},
        "duration_seconds": duration_seconds,
        "peak_gpu_memory_allocated_bytes": torch.cuda.max_memory_allocated(),
        "peak_gpu_memory_reserved_bytes": torch.cuda.max_memory_reserved(),
        "log_history": trainer.state.log_history,
        "package_versions": {name: version(name) for name in ("torch", "transformers", "peft", "trl", "accelerate", "bitsandbytes", "datasets")},
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
