"""Small assert-based checks for dataset and API output validation logic."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.main import normalize_ids
from fastapi import HTTPException


def task(task_id, title, dependencies=None, children=None):
    return {"id": task_id, "title": title, "description": title, "parent_id": None,
            "prerequisites": [], "dependencies": dependencies or [], "difficulty": "beginner",
            "completion_criteria": "Done", "implementation_logic": "Do it", "learning_requirements": [],
            "instructions": ["Do it"], "children": children or []}


def main():
    plan = {"goal_analysis": "small", "clarifying_questions": [], "requirements": [],
            "major_components": ["one"], "tasks": [task("a", "First"), task("b", "Second", ["a"])]}
    normalized = normalize_ids(plan, "A goal")
    first, second = normalized["tasks"]
    assert first["id"] != second["id"] and second["dependencies"] == [first["id"]]
    assert normalize_ids({"goal_analysis": "small", "clarifying_questions": [], "requirements": [],
                          "major_components": ["one"], "tasks": [task("a", "First"), task("b", "Second", ["a"])]}, "A goal")["tasks"][0]["id"] == first["id"]
    cyclic = {"goal_analysis": "small", "clarifying_questions": [], "requirements": [], "major_components": [],
              "tasks": [task("a", "First", ["b"]), task("b", "Second", ["a"])]}
    try:
        normalize_ids(cyclic, "A goal")
    except HTTPException as exc:
        assert exc.status_code == 502
    else:
        raise AssertionError("dependency cycle was accepted")
    print("API normalization checks passed")


if __name__ == "__main__":
    main()
