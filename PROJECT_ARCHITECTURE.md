# Project architecture

> **Superseded:** GoalMind's main model is now SmolLM2-135M-Instruct (see [`small/README.md`](small/README.md)). This card describes the legacy Qwen2.5-3B pipeline.

The intended pipeline is: pinned Qwen2.5-3B-Instruct base model → conversational JSONL dataset → structural validation → QLoRA adapter training → locked-prompt comparative evaluation → local FastAPI inference service. The base model is stored separately from adapters and final exports so training never overwrites it.

Current implementation includes the Phase A environment evidence, a small synthetic dataset generator/validator, baseline and adapter evaluation runners, a gated QLoRA training script, and a guarded FastAPI service. Baseline inference, training, and evaluation have not run. The workspace has no CUDA GPU and model weight download stalled, so these stages require a working Linux GPU environment and a completed base snapshot.
