"""Check every generated example and make sure no goal leaks between splits."""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import check_plan  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"


def main():
    goals, bad = {}, 0
    for split in ("train", "validation", "test"):
        rows = [json.loads(line) for line in open(DATA / f"{split}.jsonl", encoding="utf-8")]
        cats = Counter(r["category"] for r in rows)
        lengths = []
        for r in rows:
            goal, plan = r["messages"][0]["content"], r["messages"][1]["content"]
            _, problems = check_plan(plan, goal)
            if problems:
                bad += 1
                print(f"[{split}] {goal!r}: {problems}")
            goals.setdefault(goal, set()).add(split)
            lengths.append(len(plan))
        print(f"{split}: {len(rows)} examples, plan length {min(lengths)}-{max(lengths)} chars, "
              f"{len(cats)} categories")
    leaks = [g for g, s in goals.items() if len(s) > 1]
    if leaks:
        print(f"{len(leaks)} goals appear in more than one split, e.g. {leaks[:3]}")
    if bad or leaks:
        sys.exit(1)
    print("All examples valid; no goal overlap between splits.")


if __name__ == "__main__":
    main()
