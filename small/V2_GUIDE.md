# GoalMind v2: realistic data + bigger model

v1 learned from 3,000 template-generated examples, so it copies templates and invents plans for anything that isn't a goal.
v2 fixes this by **distillation**: an open 7B teacher model (Qwen2.5-7B-Instruct, Apache-2.0) writes thousands of varied,
realistic examples, and we train small models on them.

| | v1 | v2 |
|---|---|---|
| Training data | 3,000 template plans, 8 categories | ~10,000 teacher-written examples, 21 categories (+3 held out for testing), 8 writing styles |
| Non-goals ("explain…", "give me the code", "hi") | Invents a plan | Short polite reply: `{"reply": "..."}` |
| Follow-ups ("add a login step", "make it shorter") | No memory | Sees the previous exchange; returns the updated plan |
| Python syntax ("how does a for loop work?") | Invents a plan | Explains the logic simply + a short example + what it prints. **Every example in the training data was run and checked** |
| Models trained | SmolLM2-135M | SmolLM2-135M **and** SmolLM2-360M, compared side by side |
| Evaluation | Template overlap | Right kind of answer, valid output, follow-up obeyed, **syntax examples that really run**, **plan quality graded 1-5 by the teacher** |

## Run it on Vast

**Machine:** RTX 3090, 4090 or A5000 (**24 GB** needed for the teacher), PyTorch template, **60 GB disk**.
Disk size can't be changed after renting. On a machine with less disk, use the 4-bit teacher, which needs about
16 GB free instead of 30: put `TEACHER=Qwen/Qwen2.5-7B-Instruct-AWQ` in front of each `bash run_v2_on_gpu.sh` command.
The script checks free space before downloading anything.

1. Build the bundle from the repository root with `git archive -o small_v2.zip HEAD small`, upload `small_v2.zip` in Jupyter and unzip it:
   ```bash
   python -m zipfile -e small_v2.zip . && cd small
   ```
2. *(Optional, for a v1 vs v2 comparison)* upload your current model folder to `small/outputs/goalmind-small/`
   (`model.safetensors`, `config.json`, `generation_config.json`, the tokenizer files and `chat_template.jinja`).
3. **Dry run first** (about 15–20 minutes): it catches setup problems before you pay for the full run.
   ```bash
   SCALE=0.05 bash run_v2_on_gpu.sh 2>&1 | tee dry_run.log
   ```
   It should end with "Done in N min". The scores will be poor; the dataset is tiny.
4. **Full run** (roughly 2–3 hours):
   ```bash
   rm -rf data_v2 outputs/v2-* outputs/eval_v2
   bash run_v2_on_gpu.sh 2>&1 | tee run_v2.log
   ```
   If the browser tab disconnects, the run stops. Start it with `nohup … &` or inside `tmux` if your connection is shaky.
5. Download `goalmind-v2-results.tgz` and `outputs/eval_v2/EVAL_V2.md`, then **delete the instance**.

**Rough time:** installing and downloading about 20 min, generating data 45–75 min, training about 40 min,
evaluating and grading about 15 min. Check the hourly price you rent at to estimate the cost.

## Pick the winner and use it

`EVAL_V2.md` compares the models. Look at **"Right kind of answer"**, **"Follow-up instruction followed"**,
**"Syntax examples that print exactly what the answer says"** and the **teacher's quality grade** for unseen topics. The 360M model should score higher but answers roughly 2–3× slower on a CPU.

To use a v2 model, copy its folder (e.g. `outputs/v2-360m`) onto your laptop and start the server with it:
```powershell
$env:GOALMIND_MODEL="outputs\v2-360m"
uvicorn server:app --host 127.0.0.1 --port 8000
```
`/health` will show `"format": 2`. The web app then gets text replies for non-goals and follow-ups with context
automatically; with the old model it behaves exactly as before.

## Files

| File | Purpose |
|---|---|
| `distill/seeds.py` | Categories, people, writing styles, non-goal and follow-up types, 42 Python topics (edit these to steer the data) |
| `scripts/code_check.py` | Runs each Python example (3 s limit, temp folder, no input/network/system imports) and checks its printed output |
| `distill/generate.py` | Teacher pipeline: goals → plans → non-goals → follow-ups; validates and de-duplicates everything |
| `scripts/train.py` | `--format 2 --data data_v2` trains on full conversations (only the last answer is learned) |
| `scripts/evaluate_v2.py` | Side-by-side comparison + teacher grading; writes `outputs/eval_v2/EVAL_V2.md` |
| `run_v2_on_gpu.sh` | All of the above in one command |
| `data_v2/samples.md` | (after a run) 12 random training examples to read through |

## About the Python syntax answers

GoalMind explains how a piece of Python works and shows a short example; it still won't write whole programs
("give me the full code for a calculator" gets a polite redirect to the plan). While building the data, every example
the teacher writes is executed: if it crashes or prints something different from what the explanation says, the example
is thrown away. Three topics (generators, sets, enumerate/zip) are kept out of training to test how the model explains
topics it hasn't seen. Expect small models to get simple topics (loops, if/else, lists, functions) right far more often
than advanced ones (generators, decorators); the evaluation measures exactly this.
