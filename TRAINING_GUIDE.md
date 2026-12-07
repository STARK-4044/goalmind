# Training guide

Training uses supervised fine-tuning with QLoRA: frozen 4-bit NF4 base weights, LoRA adapters, gradient checkpointing, and paged AdamW 8-bit. Precision uses BF16 when the GPU supports it and FP16 otherwise. The script derives accumulation steps from detected VRAM, uses a one-example micro-batch, 2,048-token maximum length, one initial epoch, 1.5e-4 learning rate, and 4% warmup.

The training script refuses to run without CUDA, BitsAndBytes import support, adequate VRAM/disk, dataset sizes of at least 100/20/20, and both pinned base-model shards. This is only a preflight gate; inspect the examples, run a one-step GPU smoke test, and confirm semantic dataset quality before full training. Keep exact environment/package versions with each run. Resume and best-checkpoint behavior use Transformers Trainer checkpoints; the best adapter is written under the experiment directory.

Commands from this folder:

```bash
python scripts/validate_dataset.py
python scripts/preflight.py
python scripts/train.py
python scripts/evaluate.py --adapter experiments/qlora-001/best-adapter
```

No training run has been performed. The current pilot intentionally fails the dataset-size gate.
