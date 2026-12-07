"""Validate conversational JSONL pilot shape, IDs, and dependency graphs."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def validate_record(row):
    messages = row.get("messages", [])
    assert len(messages) == 2 and [m.get("role") for m in messages] == ["user", "assistant"]
    assert messages[0].get("content", "").strip()
    plan = json.loads(messages[1]["content"])
    required = {"goal_analysis", "clarifying_questions", "requirements", "major_components", "tasks", "recommended_technologies"}
    assert required <= plan.keys()
    tasks = plan["tasks"]
    ids = [t["id"] for t in tasks]
    assert len(ids) == len(set(ids))
    titles = [t["title"].strip().casefold() for t in tasks]
    assert len(titles) == len(set(titles)), "duplicate task titles"
    known = set(ids)
    for task in tasks:
        assert task["title"].strip() and task["description"].strip() and task["completion_criteria"]
        assert task["difficulty"] in {"beginner", "intermediate", "advanced"}
        assert task["parent_id"] is None or task["parent_id"] in known
        assert not set(task["dependencies"]) & {task["id"]}
        assert set(task["dependencies"]) <= known
    visiting, visited = set(), set()
    by_id = {t["id"]: t for t in tasks}
    def visit(task_id):
        if task_id in visiting:
            raise ValueError(f"dependency cycle at {task_id}")
        if task_id not in visited:
            visiting.add(task_id)
            for dependency in by_id[task_id]["dependencies"]:
                visit(dependency)
            visiting.remove(task_id)
            visited.add(task_id)
    for task_id in ids:
        visit(task_id)
    visiting.clear()
    visited.clear()
    def visit_parent(task_id):
        if task_id in visiting:
            raise ValueError(f"parent cycle at {task_id}")
        if task_id not in visited:
            visiting.add(task_id)
            parent = by_id[task_id]["parent_id"]
            if parent:
                visit_parent(parent)
            visiting.remove(task_id)
            visited.add(task_id)
    for task_id in ids:
        visit_parent(task_id)
    return hashlib.sha256(messages[0]["content"].strip().lower().encode()).hexdigest()


def main():
    seen = {}
    counts = {}
    for split in ("train", "validation", "test"):
        path = ROOT / "dataset" / f"{split}.jsonl"
        hashes, count = set(), 0
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            try:
                row = json.loads(line)
                digest = validate_record(row)
                assert digest not in hashes, f"duplicate prompt in {split}"
                hashes.add(digest)
                if digest in seen:
                    raise ValueError(f"data leakage: same prompt in {split} and {seen[digest]}")
                seen[digest] = split
                count += 1
            except Exception as exc:
                raise ValueError(f"{path.name}:{line_number}: {exc}") from exc
        counts[split] = count
    print(json.dumps({"valid": True, "examples": counts, "total": sum(counts.values())}))


if __name__ == "__main__":
    main()
