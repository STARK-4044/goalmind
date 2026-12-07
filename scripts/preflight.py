"""Fail closed unless dataset scale and CUDA/BitsAndBytes preflight are adequate."""
import json
import shutil
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]


def count_rows(path):
    return sum(1 for line in path.open(encoding="utf-8") if line.strip())


def main():
    import subprocess
    import sys
    subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_dataset.py")], check=True)
    if not torch.cuda.is_available():
        raise SystemExit("FAIL: CUDA GPU is unavailable")
    props = torch.cuda.get_device_properties(0)
    vram_gib = props.total_memory / 1024**3
    if vram_gib < 16:
        raise SystemExit(f"FAIL: {vram_gib:.1f} GiB VRAM; at least 16 GiB recommended")
    if shutil.disk_usage(ROOT).free < 30 * 1024**3:
        raise SystemExit("FAIL: less than 30 GiB free disk for model, checkpoints, and cache")
    counts = {name: count_rows(ROOT / "dataset" / f"{name}.jsonl") for name in ("train", "validation", "test")}
    if counts["train"] < 100 or counts["validation"] < 20 or counts["test"] < 20:
        raise SystemExit(f"FAIL: pilot dataset is too small for training/evaluation: {counts}")
    try:
        import bitsandbytes as bnb
        _ = bnb.nn.Linear4bit
    except Exception as exc:
        raise SystemExit(f"FAIL: BitsAndBytes 4-bit import: {exc}")
    torch.cuda.reset_peak_memory_stats()
    report = {
        "gpu": props.name, "vram_gib": round(vram_gib, 2),
        "bf16_supported": torch.cuda.is_bf16_supported(),
        "dataset_rows": counts, "micro_batch_size": 1,
        "gradient_accumulation_steps": 4 if vram_gib >= 24 else 8,
        "status": "hardware and dataset size checks passed; run a one-step 4-bit load/backward smoke test before full training"
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
