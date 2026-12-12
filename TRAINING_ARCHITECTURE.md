# GoalMind: model, training pipeline and methods

This document explains how GoalMind v2 was built: which model it uses, how the training data was made, how the model was trained and evaluated, and how it runs behind the app. The numbers come from the full training run on an RTX 3090 (Vast.ai, December 2026).

- [1. Overview](#1-overview)
- [2. The base model](#2-the-base-model)
- [3. Output format](#3-output-format)
- [4. Data: distillation from a teacher model](#4-data-distillation-from-a-teacher-model)
- [5. Fine-tuning](#5-fine-tuning)
- [6. Evaluation](#6-evaluation)
- [7. Inference and serving](#7-inference-and-serving)
- [8. Results](#8-results)
- [9. History: v1 and the original 3B plan](#9-history-v1-and-the-original-3b-plan)
- [10. Known limitations and next steps](#10-known-limitations-and-next-steps)

---

## 1. Overview

GoalMind uses **knowledge distillation**: a large model writes the training examples, and a small model learns to imitate them.

- The **teacher** is Qwen2.5-7B-Instruct (7 billion parameters, Apache-2.0). It writes goals, plans, replies and follow-up conversations. Every output is checked by code before it is kept.
- The **students** are SmolLM2-135M-Instruct and SmolLM2-360M-Instruct, about 20–50 times smaller. Each is **fully fine-tuned** on the teacher's examples, meaning every weight is updated rather than a small adapter.
- The **winner** is SmolLM2-360M. It runs on a laptop CPU behind a FastAPI server.

```mermaid
flowchart LR
    S[Seed lists<br/>25 categories, people,<br/>styles, 42 Python topics] --> G1
    subgraph T[Teacher: Qwen2.5-7B-Instruct on vLLM]
        G1[1 Goals] --> G2[2 Plans]
        G3[3 Non-goal replies]
        G4[3b Python syntax answers]
        G5[4 Follow-up conversations]
    end
    G2 --> V{Validate, repair,<br/>dedupe, run code}
    G3 --> V
    G4 --> V
    G5 --> V
    V --> D[(data_v2<br/>train 11,444 / val 467 / test 580)]
    D --> F1[Fine-tune SmolLM2-135M]
    D --> F2[Fine-tune SmolLM2-360M]
    F1 --> E[Evaluate on test set<br/>+ teacher grades plans 1-5]
    F2 --> E
    E --> W[Pick 360M] --> SV[FastAPI server, CPU] --> APP[React app]
```

The whole GPU pipeline is one script, `small/run_v2_on_gpu.sh`. It took about 2 hours: 51 min generating data, 22 min training the 135M, 19 min training the 360M, and the rest evaluating.

## 2. The base model

Both students are decoder-only transformers that follow the Llama architecture. They were pretrained and instruction-tuned by Hugging Face.

| | SmolLM2-135M-Instruct | SmolLM2-360M-Instruct (used) |
| --- | --- | --- |
| Parameters | ≈135 M | ≈362 M |
| Layers | 30 | 32 |
| Hidden size | 576 | 960 |
| Feed-forward size | 1,536 | 2,560 |
| Attention heads / key-value heads | 9 / 3 | 15 / 5 |
| Head size | 64 | 64 |
| Vocabulary | 49,152 tokens | 49,152 tokens |
| Max context | 8,192 tokens | 8,192 tokens |
| Model file (bf16) | ≈270 MB | ≈724 MB |

Architecture features (from the model config):
- **Grouped-query attention (GQA):** every 3 query heads share one key/value head. This makes the attention cache 3× smaller, which helps on CPU.
- **RoPE position embeddings** (θ = 100,000), **RMSNorm** and **SiLU-gated feed-forward layers** (SwiGLU), as in Llama.
- **Tied embeddings:** the input embedding and the output layer share one 49,152 × hidden matrix. That matrix is a large part of a small model: 47 M of the 362 M parameters.

**Why these models:**
- They're small enough to train fully on one 24 GB GPU in minutes, and to run on a CPU.
- They're already instruction-tuned and have a chat template, so fine-tuning only has to teach the task, not how to chat.
- They're Apache-2.0 licensed.

Two sizes were trained to see how much model size matters for this task (see [§8](#8-results)).

## 3. Output format

Every answer from the model is a single JSON object, in one of two shapes.

**A plan**, for goals and for requests to change a plan:
```json
{"goal": "build a todo app with React in 2 weeks",
 "analysis": "One sentence on what matters most.",
 "questions": ["Only questions whose answer would change the plan (0-3)"],
 "tasks": [
   {"id": "t1", "title": "Short imperative step", "depends_on": [], "done_when": "A checkable finish line."},
   {"id": "t2", "title": "...", "depends_on": ["t1"], "done_when": "..."}
 ]}
```
`depends_on` makes the plan a dependency graph rather than a plain list. Steps that can be done in parallel depend on the same earlier step.

**A reply**, for greetings, off-topic messages, questions about a step, thanks and Python syntax questions:
```json
{"reply": "Short text. Syntax answers contain an explanation, a ```python``` example, its Output, and a tip."}
```

**Conversation format.** The model sees a fixed system prompt (`SYSTEM_V2` in `small/scripts/common.py`) and then up to one earlier exchange, so a follow-up looks like this:
```
system:    You are GoalMind, a planning assistant ...
user:      <goal>
assistant: <plan JSON>
user:      <follow-up, e.g. "add a step for testing">
assistant: <updated plan JSON, or a reply>   ← the only part trained on
```

The trained model folder contains `goalmind_format.json` (`{"format": 2, "history": true, ...}`), which tells the server to use this format rather than the older v1 one.

## 4. Data: distillation from a teacher model

Code: `small/distill/generate.py` (pipeline), `small/distill/seeds.py` (seed lists), `small/scripts/code_check.py` (code sandbox).

### 4.1 Teacher setup

- Model: `Qwen/Qwen2.5-7B-Instruct`, run with **vLLM** for fast batched generation. All prompts of a stage are sent at once.
- Settings: context 4,096 tokens, 90% of GPU memory, top-p 0.95, fixed seed 33.
- **Validate, retry, drop:** every output is parsed and checked by code. Failures are retried once, then dropped, and the reason is counted in `stats.json`.
- **Few-shot rules:** each prompt contains strict written rules and a worked example (e.g. a complete calculator plan).

### 4.2 Diversity from seed lists

To avoid thousands of near-identical goals, each goal request combines random picks from:
- **25 categories**, each with subtopics. Examples: web app, IoT and electronics, exam preparation, freelancing, cooking, events and trips.
- **People** (e.g. a diploma student, a small-shop owner, a parent) and **writing styles** (short and lowercase, with typos, detailed with dates and budgets, a question...).

Three categories are **held out**: gardening, volunteering and community, and photography and video. They're used only in the test set, to measure whether the model handles topics it never trained on.

### 4.3 The five stages

| Stage | What the teacher writes | Temp. | Checks applied | Kept |
| --- | --- | --- | --- | --- |
| 1. Goals | 6 goals per request, 75 requests per category (14 for held-out ones) | 1.0 | 3–45 words, ≤300 chars, no JSON inside; exact and near duplicates removed | 9,589 goals after dedupe |
| 2. Plans | One plan per goal | 0.6 | Valid JSON, repaired to the schema, 3–10 tasks, length limits, sensible dependencies | 9,513 of 9,589 requests (99%) |
| 3. Non-goals | Off-topic messages + short polite replies (greetings, trivia, "write me a whole app", homework...) | 1.0 | Reply 1–3 sentences, ≤300-char message, not a duplicate of any goal | 247 of 250 requests |
| 3b. Python syntax | Question, explanation and example for 42 Python topics | 0.8 | **Code is executed**; real output inserted (see 4.4) | 956 verified answers |
| 4. Follow-ups | A follow-up message to an existing plan + the updated plan or a reply | 0.8 | The edit must really happen (see 4.5) | 1,506 of 2,000 |

Lower temperature for plans (0.6) keeps them careful. Higher temperature for goals and messages (1.0) makes them varied.

**Near-duplicate removal:** within a category, a goal is dropped if its set of words overlaps an earlier goal's by 80% or more (Jaccard similarity ≥ 0.8).

**Plan repair** (`repair_plan` in `common.py`) fixes small slips instead of throwing the plan away: it renumbers task ids t1, t2, ..., drops dependencies on missing or later tasks, removes empty or duplicate steps, trims whitespace and keeps at most 3 questions. The `goal` field is always set to the user's exact text. Plans that are still bad are rejected with a reason. In the full run there were 365 plans that weren't JSON, 194 with a broken structure, and 5 that were too long.

### 4.4 Python syntax answers: run the code, don't trust the teacher

Small models (and even 7B teachers) often state the wrong output for a code example. So the teacher doesn't write the output at all:

1. The teacher writes plain text with sections: `QUESTION / EXPLANATION / CODE / TIP`. Plain text is used because, when asked for JSON, the teacher kept putting raw newlines inside JSON strings.
2. The code is run in a sandbox (`code_check.py`):
   - a separate `python -I -S` process in a temporary folder, with a 3-second timeout and no input;
   - at most 14 lines;
   - `input`, `eval`, `exec` and imports such as `os`, `sys`, `subprocess` are blocked.
3. The **real printed output** is inserted under `Output:`. The finished answer is then checked again end to end.

Of 1,208 attempts, 956 were verified. Failures: code crashed or used blocked features (201), bad layout (35), no output or output too long (5), and answer too long (11).

Three topics are held out for testing: generators and `yield`, sets, and `enumerate()`/`zip()`.

### 4.5 Follow-ups

Each training follow-up is attached to a plan from the training split. Test follow-ups are attached to test plans, so no test goal ever appears in training.

The follow-up kinds are:
- **Change the plan:** add a step, remove a step, make it shorter, change a tool, change the deadline.
- **Reply:** explain a step, show code for a step, answer one of the plan's questions, say thanks.

Plan changes are checked mechanically. For example, "add" must produce more tasks, "remove", "shorter" and "deadline" must produce fewer, and the task titles must change. Without this check, the teacher often returned the old plan unchanged, which would teach the student to ignore requests.

### 4.6 Final dataset

| Split | Conversations | Contents |
| --- | --- | --- |
| Train | 11,444 | 8,825 plans · 999 non-goal replies · 277 syntax answers · 1,343 follow-ups |
| Validation | 467 | 300 plans · 60 non-goals · 40 syntax · 67 follow-ups |
| Test | 580 | 150 seen-topic plans · 150 **unseen-topic** plans · 100 non-goals · 60 syntax · 24 **unseen-topic** syntax · 96 follow-ups |

Files are in `small/data_v2/`: `train.jsonl`, `validation.jsonl`, `test.jsonl`, `stats.json` (all counts and reject reasons) and `samples.md` (random examples to read). The dataset has a version and scale stamp. The GPU script rebuilds it automatically if either changes, so a quick test run (`SCALE=0.05`) never leaks into a full run.

## 5. Fine-tuning

Code: `small/scripts/train.py`, built on Hugging Face `transformers` `Trainer`.

### 5.1 Method

- **Full fine-tuning:** all parameters are trained, with no LoRA. At 135–360 M parameters this fits easily on a 24 GB GPU and learns the format more reliably than an adapter.
- **Loss masking:** the prompt (system prompt, earlier turns, and the user's last message) gets label `-100`. Only the **final assistant answer** contributes to the loss, so the model learns to answer, not to repeat users. The code checks that the chat template's prompt is an exact prefix of the full conversation before masking.
- **No truncation:** examples longer than the maximum length are skipped rather than cut off, because a cut-off JSON would teach broken output.
- **Dynamic padding:** each batch is padded only to its longest example.

### 5.2 Hyperparameters

| | 135M | 360M |
| --- | --- | --- |
| Epochs | 3 | 2 |
| Peak learning rate | 2e-4 | 1e-4 |
| Schedule | cosine decay, 3% linear warm-up | same |
| Optimizer | AdamW (Trainer default), weight decay 0.01 | same |
| Batch | 4 per step × 4 gradient-accumulation steps = **16** | same |
| Max sequence length | 1,536 tokens | same |
| Precision | bf16 mixed precision | same |
| Evaluation / checkpoint | every half epoch; **best validation loss** kept | same |
| Seed | 33 | 33 |
| GPU memory (peak) | 8.1 GB | 12.6 GB |
| Training time (RTX 3090) | 22.4 min | 18.7 min |
| Best validation loss | 0.636 | **0.589** |

**Why these choices:**
- The larger model gets a lower learning rate and fewer epochs, because bigger models overfit a fixed dataset sooner.
- Gradient accumulation was needed because of the large vocabulary. The output layer produces a 49,152-wide score for every token. At batch 16 × ~1,200 tokens, that score tensor alone needed 3.5 GB more than the GPU had free. Batch 4 × 4 accumulation trains on the same effective batch of 16 with a quarter of the memory. `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` reduces memory fragmentation.

## 6. Evaluation

Code: `small/scripts/evaluate_v2.py`. Report: `small/outputs/eval_v2/EVAL_V2.md`.

Every model answers every test conversation with **greedy decoding** (no sampling, up to 900 new tokens). The answers are then scored automatically.

| Metric | Meaning |
| --- | --- |
| Right kind | Plan when a plan was expected, reply when a reply was expected |
| Valid | Parses and passes the same checks the server uses |
| Followed | For plan-change follow-ups: the change was actually made (same rule as in data generation) |
| Task count close | Number of tasks within ±2 of the teacher's plan |
| Questions match | Asks clarifying questions when the teacher's plan did |
| Has example / runs / output correct | For syntax answers: includes code, the code runs in the sandbox, the printed output matches what the answer claims |
| Judge score (1–5) | The teacher grades each plan for specificity, order and actionable steps. The teacher's own plans are graded too, as a reference |

Results are reported separately for **seen** and **unseen** (held-out) topics, to measure generalisation and not just memorisation.

**Caveat:** the judge is the same model that wrote the training data, so it may favour plans that look like its own. Scores are best read as a comparison between the students, not as an absolute quality measure.

## 7. Inference and serving

Code: `small/server.py` (FastAPI). The frontend is in `frontend/`.

1. **Sign-in check:** every request must carry a Supabase access token. The server verifies it against Supabase's public keys (JWKS: ES256, RS256 or EdDSA). Older HS256 tokens are checked by asking Supabase directly. Issuer, audience, expiry and role are all checked.
2. **Rate limit:** 20 requests per minute per user (configurable).
3. **Prompt:** the system prompt, the latest plan exchange (sent by the app), and the new message are put through the model's chat template.
4. **Generation:** greedy decoding, up to 900 new tokens, on CPU with PyTorch. One request runs at a time.
5. **Post-processing:**
   - parse the JSON, tolerating small mistakes;
   - repair the plan;
   - recover replies whose closing `"}` is missing or that contain unescaped quotes in code;
   - flag garbled output: long words that appear neither in the model's vocabulary, the training data, nor the user's message.
6. The app shows plans as a numbered task list and replies as text, with code blocks and a Copy button. Chats are saved per user in Supabase Postgres with row-level security.

Speed: roughly 10–30 seconds per answer on a laptop CPU for the 360M.

## 8. Results

Full results are on the 580-conversation test set.

| | v2-135M | **v2-360M** |
| --- | --- | --- |
| Right kind of answer | 96–100% | 92–100% |
| Valid output | 97–100% | 92–100% |
| Plan quality, seen topics (judge; teacher = 4.49) | 3.97 | **4.22** |
| Plan quality, unseen topics (teacher = 4.53) | 3.99 | **4.01** |
| Plan-change follow-ups actually carried out | 36% | **48%** |
| Syntax answers with a code example | **62%** | 15% |
| Syntax examples whose output is correct | 13% | 7% |

**Choice: the 360M**, because plans are the main job and it writes better ones. The 135M is better at including code in syntax answers, but its examples are rarely correct either.

What the numbers show:
- **Format is solved.** Both models produce valid JSON almost every time, including on topics they never trained on.
- **Plan quality scales with size:** the 360M closes about half the gap between the 135M and the 7B teacher on seen topics.
- **Rare skills are weak.** Syntax answers were only 2.4% of the training data (277 of 11,444) and plan-change follow-ups about 6%. The models saw too few examples to learn them well. Some syntax explanations are factually wrong.

## 9. History: v1 and the original 3B plan

1. **Original plan:** QLoRA fine-tuning of Qwen2.5-3B-Instruct (files in `scripts/`, `backend/`, `dataset/` at the project root). This never trained: the base weights were incomplete, and the pilot dataset had only 6 examples. Those files were removed from the repository in the `cleanup/v1-v2` cleanup; they remain in git history before that commit.
2. **v1 (`small/outputs/goalmind-small`):** SmolLM2-135M fully fine-tuned on plans built from templates by `small/scripts/generate_data.py`. It reached 99% valid plans (98% on unseen topics), against 0% for the untuned base model. But the plans were generic, there was no conversation history, and anything that wasn't a goal came out as a forced plan.
3. **v2 (this document):** replaced templates with distillation from a 7B teacher. Added replies, follow-ups with history and Python syntax answers, plus the 360M size.

Lessons learned along the way:
- Two dry runs at 5% scale caught a full disk (the teacher alone is about 15 GB), an out-of-memory crash, and a syntax stage that kept 0 examples. All of this cost minutes instead of a full run.
- Letting the teacher write code output was unreliable. Running the code fixed it.

## 10. Known limitations and next steps

**Limitations**
- The app keeps only one earlier exchange (the latest plan) as context. A long conversation loses everything older.
- A vague "ok next" isn't a follow-up kind the model was trained on.
- Syntax explanations can be wrong, and the code examples are often missing or incorrect.
- English only. The judge may be biased towards the teacher's own style.

**Next steps** (no new teacher run needed for the first two, since `data_v2` is saved):
1. **Rebalance and retrain the 360M:** repeat syntax and plan-change examples about 4× so they make up a larger share of training. This needs under an hour of GPU time.
2. **Add a "next step" follow-up kind** so "ok next" walks through the plan one task at a time. This requires a small teacher run for just that stage.
3. Grade with a different judge model than the teacher, and spot-check plans by hand.
4. Make CPU answers faster: shrink the model to 8-bit or 4-bit, or export it to ONNX.
