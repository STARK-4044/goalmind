#!/usr/bin/env bash
# GoalMind v2 on a rented 24 GB GPU (RTX 3090 / 4090 / A5000): generate data with a teacher model,
# train two candidates, compare them, pack the results.
#   bash run_v2_on_gpu.sh 2>&1 | tee run_v2.log
# Quick dry run first (about 10 minutes, tiny dataset):  SCALE=0.05 bash run_v2_on_gpu.sh
# Optional: put the old model in outputs/goalmind-small to include it in the comparison.
set -euo pipefail
cd "$(dirname "$0")"

TEACHER="${TEACHER:-Qwen/Qwen2.5-7B-Instruct}"
SCALE="${SCALE:-1.0}"
START=$(date +%s)
step() { echo; echo "== [$(( ($(date +%s) - START) / 60 )) min] $*"; }

step "GPU"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
MEM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -1)
if [ "$MEM" -lt 22000 ]; then echo "Need a GPU with 24 GB for the 7B teacher (this one has ${MEM} MiB)."; exit 1; fi

step "Install vLLM (brings its own PyTorch) and training packages"
pip install -q vllm "transformers>=4.46" accelerate
python -c "import vllm, torch; print('vllm', vllm.__version__, '| torch', torch.__version__, '| cuda', torch.cuda.is_available())"

step "Generate data with $TEACHER (scale $SCALE)"
if [ -f data_v2/train.jsonl ] && [ "${REGENERATE:-0}" != "1" ]; then
  echo "data_v2 already exists; skipping (set REGENERATE=1 to rebuild)"
else
  python distill/generate.py --teacher "$TEACHER" --scale "$SCALE"
fi
python - <<'PY'
import json; s = json.load(open("data_v2/stats.json"))
print({k: s[k]["total"] for k in ("train", "validation", "test")}, "| generation minutes:", s.get("minutes"))
PY

step "Train candidate 1: SmolLM2-135M"
python scripts/train.py --model HuggingFaceTB/SmolLM2-135M-Instruct --data data_v2 --format 2 \
  --max-len 1280 --epochs 3 --lr 2e-4 --batch 16 --out outputs/v2-135m

step "Train candidate 2: SmolLM2-360M"
python scripts/train.py --model HuggingFaceTB/SmolLM2-360M-Instruct --data data_v2 --format 2 \
  --max-len 1280 --epochs 2 --lr 1e-4 --batch 16 --out outputs/v2-360m

MODELS="outputs/v2-135m outputs/v2-360m"
[ -f outputs/goalmind-small/model.safetensors ] && MODELS="outputs/goalmind-small $MODELS"

step "Evaluate: $MODELS"
python scripts/evaluate_v2.py --models $MODELS

step "Teacher grades plan quality"
python scripts/evaluate_v2.py --models $MODELS --judge "$TEACHER"

step "Pack results"
rm -rf outputs/v2-135m/checkpoints outputs/v2-360m/checkpoints
tar czf goalmind-v2-results.tgz data_v2 outputs/v2-135m outputs/v2-360m outputs/eval_v2
ls -lh goalmind-v2-results.tgz
echo "Done in $(( ($(date +%s) - START) / 60 )) min. Download goalmind-v2-results.tgz, then DELETE the instance."
