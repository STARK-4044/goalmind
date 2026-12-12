# GoalMind-small

A small goal → plan model: **SmolLM2-135M-Instruct**, fully fine-tuned on 3,000 synthetic goal/plan pairs.
This is GoalMind's main model. It replaced the earlier Qwen2.5-3B pipeline, which is still in the repository root as a legacy option.

- **Base model:** `HuggingFaceTB/SmolLM2-135M-Instruct` (Apache-2.0, so commercial use is allowed)
- **Output:** one compact JSON plan per goal (example below)
- **Cost:** ₹0 on Kaggle or Colab, or roughly ₹10–20 of GPU time on Vast.ai/RunPod

## Example of the target format

The model is trained to write plans like this one (wording will vary slightly). Goal: `Build a recipe manager web app with a shopping list and deploy it`

```json
{"goal":"Build a recipe manager web app with a shopping list and deploy it",
 "analysis":"Web app for shopping list; agree the data model before building screens.",
 "questions":["Will more than one person use it, or is it single-user?","Do you already have a hosting provider or domain?"],
 "tasks":[
  {"id":"t1","title":"Define features and users for the recipe manager","depends_on":[],"done_when":"Features (shopping list) and their users are written down."},
  {"id":"t2","title":"Design the data model","depends_on":["t1"],"done_when":"Every field the features need is listed with its type."},
  {"id":"t3","title":"Set up the project","depends_on":["t1"],"done_when":"The empty project builds and runs locally."},
  {"id":"t4","title":"Build shopping list","depends_on":["t2","t3"],"done_when":"The shopping list feature works end to end with saved data."},
  {"id":"t5","title":"Test the main workflows","depends_on":["t4"],"done_when":"Every feature passes manual checks with no errors."},
  {"id":"t6","title":"Deploy the app","depends_on":["t5"],"done_when":"The app is live at a public URL and loads without errors."}]}
```

## Files

| Path | What it does |
|---|---|
| `scripts/generate_data.py` | Builds `data/train.jsonl` (3,000), `validation.jsonl` (200), `test.jsonl` (200) |
| `scripts/validate_data.py` | Checks every plan (valid JSON, ids t1..tN, dependencies only on earlier tasks) and that no goal is in two splits |
| `scripts/train.py` | Full fine-tune; the loss counts only the plan, not the prompt |
| `scripts/evaluate.py` | Scores the test set and compares with the untrained base model; writes `outputs/eval/EVAL_REPORT.md` |
| `scripts/predict.py` | Tries the trained model on your own goal |
| `run_on_gpu.sh` | Runs all of the above in one command on a GPU machine |

The test set has 100 goals on subjects seen in training and 100 on **held-out subjects** that never appear in training (gym portal, pet care tracker, Rust, Kotlin, photography studio and others). The held-out numbers show how well it generalises.

## Option 1: Kaggle, free (recommended)

1. Zip this `small` folder. From the repository root: `git archive -o small.zip HEAD small` (tracked files only, so no `.venv` or `outputs`).
2. On kaggle.com: **Create → New Notebook**. In the right panel set **Accelerator → GPU T4 x2** (or P100) and turn **Internet** on. Internet requires a phone-verified account.
3. **Add Input → Upload → New Dataset**, then upload the zip.
4. In a cell:
   ```bash
   !cp -r /kaggle/input/*/small /kaggle/working/ 2>/dev/null || (cd /kaggle/working && unzip -q /kaggle/input/*/*.zip)
   !cd /kaggle/working/small && bash run_on_gpu.sh
   ```
5. Download `goalmind-small-results.tgz` from the Output panel.

Colab works the same way. Upload the zip, run `!unzip small.zip && cd small && bash run_on_gpu.sh` with a T4 runtime.

## Option 2: Rented GPU (Vast.ai or RunPod)

1. Add the minimum credit: $5 on Vast.ai (refundable if unused when paid by card), or about $10 on RunPod.
2. Rent the cheapest **RTX 3090 / A5000 / 4090** with a **PyTorch** image (any 16–24 GB card is plenty).
3. Open JupyterLab on the machine, drag in the zip, open a terminal:
   ```bash
   unzip small.zip && cd small && bash run_on_gpu.sh
   ```
4. Download `goalmind-small-results.tgz`, then **stop and delete the instance** so it stops billing.

Expected time on a 3090 is about 10–15 minutes of training plus a few minutes of evaluation. The first real run will confirm this, because `train_meta.json` records the actual minutes and peak memory.

## Knobs

```bash
MODEL=HuggingFaceTB/SmolLM2-360M-Instruct bash run_on_gpu.sh   # bigger, smarter, still cheap
EPOCHS=2 bash run_on_gpu.sh
python scripts/generate_data.py --train 6000                     # more data
```

## Limits

The data is template-generated, so the model learns these 8 kinds of goals (web, mobile, learning, AI/ML, research, business, IoT, events) and their plan shapes well. For goals unlike any of these, expect a reasonable but generic plan. Real or hand-reviewed examples are the next step for better quality.
