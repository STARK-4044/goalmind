# GoalMind-3B

GoalMind-3B is a goal decomposition project planned around Qwen2.5-3B-Instruct. It is currently at environment audit and dataset pilot stage; **there is no trained adapter or completed baseline**.

## Current state

- Phase A local environment audit: complete.
- Phase B model metadata/license checked; model download failed with network timeout/DNS errors and baseline is blocked. Resume with `python scripts/download_model.py` when network access is stable.
- Phase C six synthetic pilot examples generated and validated; insufficient for training.
- Training, comparative evaluation, and inference deployment: not run.
- Local host has no CUDA GPU. No paid GPU was launched or budget spent.
- Base model license is non-commercial. See [license and attribution](LICENSE_AND_ATTRIBUTION.md).

## Reproduce the pilot

From this directory:

```powershell
python scripts/generate_dataset.py
python scripts/validate_dataset.py
```

## Project files

- `environment_report.json`, `environment_setup.md`, `gpu_recommendation.md`: Phase A evidence and blockers.
- `dataset/`: synthetic pilot and validator.
- `evaluations/locked_test_goals.jsonl`: shared five-prompt evaluation set for base/adapter comparisons.
- `models/base/`: metadata and small files from the interrupted pinned model download; model weight files are absent.
- `experiments/`, `evaluations/`, `reports/`: reserved for actual runs and reports.

See `docs/MODEL_CARD.md` and `dataset/DATASET_CARD.md`. Do not describe the project as fine-tuned or trained until a real run completes and its artifacts are verified.
