#!/usr/bin/env bash
# One command on the rented GPU: install, check data, train, evaluate, pack results.
#   bash run_on_gpu.sh
# Optional: MODEL=HuggingFaceTB/SmolLM2-360M-Instruct EPOCHS=3 bash run_on_gpu.sh
set -euo pipefail
cd "$(dirname "$0")"

MODEL="${MODEL:-HuggingFaceTB/SmolLM2-135M-Instruct}"
EPOCHS="${EPOCHS:-3}"
START=$(date +%s)

echo "== GPU"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

echo "== Install packages (PyTorch already comes with the RunPod PyTorch template)"
python -c "import torch; assert torch.cuda.is_available(), 'CUDA not available'; print('torch', torch.__version__)"
pip install -q "transformers>=4.46" accelerate

echo "== Check data"
[ -f data/train.jsonl ] || python scripts/generate_data.py
python scripts/validate_data.py

echo "== Train $MODEL for $EPOCHS epochs"
python scripts/train.py --model "$MODEL" --epochs "$EPOCHS"

echo "== Evaluate (fine-tuned on all 200 test goals, base model on 20 for comparison)"
python scripts/evaluate.py --model outputs/goalmind-small --base "$MODEL" --base-limit 20

echo "== Try one goal"
python scripts/predict.py "Build a recipe manager web app with a shopping list and deploy it"

echo "== Pack results"
rm -rf outputs/goalmind-small/checkpoints
tar czf goalmind-small-results.tgz outputs/
ls -lh goalmind-small-results.tgz
echo "Done in $(( ($(date +%s) - START) / 60 )) min. Download goalmind-small-results.tgz, then STOP THE POD."
