# Dataset quality report

Status: pilot generated and structural validation passed. Counts: 4 train, 1 validation, 1 test (6 total). The source is synthetic, hand-authored seed content and is not human-verified. No model output or external data has been mixed into the pilot.

Automated checks cover JSONL parsing, conversational roles, required structured response fields, non-empty task content, unique IDs and titles within a plan, valid parent/dependency references, dependency cycles, parent cycles, and duplicate prompts/data leakage across splits.

Not checked: semantic correctness of prerequisites/dependencies, breadth or balance at scale, response quality, or whether difficulty labels are calibrated. The small, shallow pilot is not suitable for training or generalization claims. Expand only after editorial review and then regenerate per-goal train/validation/test splits to prevent related-goal leakage.
