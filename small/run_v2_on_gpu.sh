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

step "Disk"
# vLLM install ~8 GB + teacher (~15 GB full precision, ~6 GB for an -AWQ teacher) + students/checkpoints ~5 GB
NEED_GB=30; case "$TEACHER" in *AWQ*|*awq*|*GPTQ*|*gptq*) NEED_GB=16 ;; esac
HF_CACHE="${HF_HOME:-$HOME/.cache/huggingface}"; mkdir -p "$HF_CACHE"
FREE_GB=$(df -Pk "$HF_CACHE" | awk 'NR==2 {print int($4/1048576)}')
echo "free: ${FREE_GB} GB (where models download) | needed: about ${NEED_GB} GB for $TEACHER"
if [ "$FREE_GB" -lt "$NEED_GB" ] && [ "${SKIP_DISK_CHECK:-0}" != "1" ]; then
  echo "Not enough disk. Free space with: pip cache purge; rm -rf ~/.cache/huggingface/hub/models--*"
  echo "or use the smaller teacher: TEACHER=Qwen/Qwen2.5-7B-Instruct-AWQ, or rent an instance with 60+ GB disk."
  echo "(Set SKIP_DISK_CHECK=1 to try anyway.)"
  exit 1
fi

step "Install vLLM (brings its own PyTorch) and training packages"
pip install -q vllm "transformers>=4.46" accelerate
pip cache purge >/dev/null 2>&1 || true   # install leftovers can take several GB
python -c "import vllm, torch; print('vllm', vllm.__version__, '| torch', torch.__version__, '| cuda', torch.cuda.is_available())"

step "Generate data with $TEACHER (scale $SCALE)"
# rebuild the data if it came from an older generator or a different SCALE (e.g. the dry run)
DATA_ID=$(python -c "import json;s=json.load(open('data_v2/stats.json'));print(s.get('generator_version',0),float(s.get('scale',0)))" 2>/dev/null || echo none)
if [ "$DATA_ID" != "4 $(python -c "print(float('$SCALE'))")" ]; then
  [ -d data_v2 ] && echo "existing data_v2 ($DATA_ID) doesn't match this run; rebuilding"
  rm -rf data_v2
fi
if [ -f data_v2/train.jsonl ] && [ "${REGENERATE:-0}" != "1" ]; then
  echo "data_v2 already exists; skipping (set REGENERATE=1 to rebuild)"
else
  python distill/generate.py --teacher "$TEACHER" --scale "$SCALE"
fi
python - <<'PY'
import json; s = json.load(open("data_v2/stats.json"))
print({k: s[k]["total"] for k in ("train", "validation", "test")}, "| generation minutes:", s.get("minutes"))
PY

# 4 examples per step x 4 steps per update = same effect as batch 16, with ~4x less GPU memory
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
rm -rf outputs/v2-135m outputs/v2-360m outputs/eval_v2

step "Train candidate 1: SmolLM2-135M"
python scripts/train.py --model HuggingFaceTB/SmolLM2-135M-Instruct --data data_v2 --format 2 \
  --max-len 1536 --epochs 3 --lr 2e-4 --batch 4 --grad-accum 4 --out outputs/v2-135m

step "Train candidate 2: SmolLM2-360M"
python scripts/train.py --model HuggingFaceTB/SmolLM2-360M-Instruct --data data_v2 --format 2 \
  --max-len 1536 --epochs 2 --lr 1e-4 --batch 4 --grad-accum 4 --out outputs/v2-360m

MODELS="outputs/v2-135m outputs/v2-360m"
[ -f outputs/goalmind-small/model.safetensors ] && MODELS="outputs/goalmind-small $MODELS"

step "Evaluate: $MODELS"
python scripts/evaluate_v2.py --models $MODELS --batch 8

step "Teacher grades plan quality"
python scripts/evaluate_v2.py --models $MODELS --judge "$TEACHER"

step "Pack results"
rm -rf outputs/v2-135m/checkpoints outputs/v2-360m/checkpoints
tar czf goalmind-v2-results.tgz data_v2 outputs/v2-135m outputs/v2-360m outputs/eval_v2
ls -lh goalmind-v2-results.tgz
echo "Done in $(( ($(date +%s) - START) / 60 )) min. Download goalmind-v2-results.tgz, then DELETE the instance."
