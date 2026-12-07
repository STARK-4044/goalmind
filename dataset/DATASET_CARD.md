# Dataset card

The current pilot contains six hand-authored synthetic examples across web development, mobile development, programming education, AI, research, and business planning. The examples are authored from reviewed seed plans by `scripts/generate_dataset.py`; they are not external data and are not human-verified. No model-generated examples are represented as human-verified.

The pilot is split into four training, one validation, and one test example. Each prompt appears in exactly one split. This split is too small for meaningful model training or performance claims; expand only after reviewing examples and adding category and complexity coverage.

Run `python scripts/generate_dataset.py` from the project root to reproduce the pilot, then `python scripts/validate_dataset.py` to check JSONL format, required plan fields, task IDs, duplicate titles, parent/dependency references, graph cycles, and prompt leakage across splits.

Known limits: the current generator has a narrow set of seed plans, shallow task trees, and no external human review. Its dependency graph checks cannot judge whether a prerequisite is semantically correct. Do not train a production model on this pilot.
