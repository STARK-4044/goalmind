# GoalMind-3B model card (development status)

> **Superseded:** GoalMind's main model is now SmolLM2-135M-Instruct (see [`small/README.md`](../small/README.md)). This card describes the legacy Qwen2.5-3B pipeline.

## Intended use

Goal decomposition into actionable, dependency-aware plans for educational and planning assistance. Users should review plans before relying on them for consequential work.

## Base model

- `Qwen/Qwen2.5-3B-Instruct`, revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`
- Architecture: `Qwen2ForCausalLM`, 3,085,938,688 parameters
- Model card reports 32,768-token context and up to 8,192 generated tokens
- Transformers `AutoTokenizer` and the repository chat template
- License: Qwen Research License Agreement, non-commercial use only

## Current status

The repository metadata and license were inspected and saved. Two attempts to download the pinned snapshot failed with read timeout and DNS resolution errors. Incomplete shard temp files remain, but there is no complete base model, baseline inference result, adapter, or fine-tuned GoalMind-3B checkpoint in this project yet. The local host has no GPU and 7.38 GiB RAM, which is insufficient for the planned training workflow.

## Training and evaluation

No training or model evaluation has been run. The six-example synthetic dataset is only a pilot and must not be treated as evidence of model quality. See `dataset/DATASET_CARD.md` and the experiment log for current status.

## Limitations

No human-reviewed evaluation exists. Plans may omit constraints, invent assumptions, or produce incorrect prerequisites. Clarifying questions should be answered before treating a plan as complete. The target GPU environment, exact dependency versions, and QLoRA memory use remain unverified.
