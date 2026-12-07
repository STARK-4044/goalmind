# Experiment log

## 2026-12-05 — Phase A audit

- Host: Windows 11 build 26200; Python 3.13.11; 7.38 GiB RAM; 49.0 GiB free workspace disk.
- No NVIDIA GPU or `nvidia-smi`; PyTorch 2.11.0+cpu; CUDA unavailable.
- Decision: do not attempt QLoRA or 3B CPU inference. No GPU rental, external upload, or spend.
- Output: `environment_report.json`, `environment_setup.md`, `gpu_recommendation.md`.

## 2026-12-05 — Base model inspection and download attempt

- Verified public, ungated Hugging Face model metadata; pinned revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`; Qwen2ForCausalLM, 3,085,938,688 parameters, 32,768-token context / 8,192-token generation limit.
- Reviewed the repository license: research license permits non-commercial use only; commercial use requires a separate license. Attribution applies to distributed improvements.
- Two pinned snapshot attempts were made with Xet disabled and a 120-second timeout; downloads failed with a read timeout and then DNS resolution failure for `huggingface.co`. Some incomplete shard temp files remain. No complete model weights or inference results. `scripts/download_model.py` records the resumable procedure.
- Baseline is blocked; `scripts/baseline.py` provides the five prompts and refuses to run without CUDA and complete weights.

## 2026-12-05 — Dataset pilot

- Generated six synthetic hand-authored examples (4/1/1 split) across six categories.
- Ran `python scripts/validate_dataset.py`: passed; no prompt leakage detected.
- This pilot is too small for training and has not been human-verified. No fine-tuning started.

## 2026-12-05 — Pipeline preparation

- Added CUDA/data preflight, QLoRA SFT entry point, baseline and adapter evaluation runners, API routes with key authentication, request limiting, stable task IDs, and output validation.
- API health check reports `blocked` because complete base shards and an adapter do not exist.
- Verification: Python compilation passed; pilot regeneration and validator passed (6 records, no leakage); API normalization self-check passed (stable IDs and dependency-cycle rejection).
- GPU preflight intentionally fails with `CUDA GPU is unavailable`. No model inference, training, or deployment occurred.
