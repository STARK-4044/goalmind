# Evaluation report

No baseline or fine-tuned model scores are available. The pinned base model's weight download did not complete, and the local environment has no CUDA GPU. No evaluation score has been fabricated.

The five locked prompts in `evaluations/locked_test_goals.jsonl` are shared by `scripts/baseline.py` and `scripts/evaluate.py`. Automated outputs cover valid JSON, required top-level fields, component/task counts, duplicate task rate, inference latency, peak GPU memory, and stored per-example responses. Semantic goal understanding, dependency correctness, coverage, actionability, and explanation quality still require human review; those fields are not inferred from structural checks.

After a verified baseline and adapter exist, run both scripts against these same prompts and compare their JSON outputs. Current dataset test split has one example and is far too small for a meaningful performance claim; do not tune against it. Expand and lock a sufficiently sized, independently authored evaluation set before interpreting results.
