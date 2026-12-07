"""Create a small, explicitly synthetic pilot dataset from reviewed seed plans."""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEEDS = [
    ("web", "Build a private to-do list web app", "Define one-user requirements before choosing UI and storage.", [
        ("requirements", "Confirm core behavior", None, [], "List create, complete, edit, delete, and offline expectations."),
        ("ui", "Build task list interface", "requirements", [], "Render task input, task rows, empty state, and completion control."),
        ("storage", "Persist tasks locally", "requirements", [], "Save tasks and reload them after a page refresh."),
        ("tests", "Test task workflows", "ui", ["storage"], "Verify create, edit, complete, delete, and reload flows."),
    ]),
    ("mobile", "Create an Android habit tracker", "Start with a single-device MVP and ask about reminders before adding them.", [
        ("scope", "Choose tracked habits and schedule", None, [], "Write the habit fields and whether reminders are required."),
        ("screens", "Implement habit list and editor", "scope", [], "Add, edit, archive, and view daily completion."),
        ("persistence", "Store habits and check-ins", "scope", [], "Data survives app restart on the same device."),
        ("verify", "Test daily check-in behavior", "screens", ["persistence"], "A habit can be checked once per local calendar day."),
    ]),
    ("learning", "Learn Python with no prior programming experience", "Use short exercises and verify understanding before adding frameworks.", [
        ("setup", "Install Python and run a script", None, [], "Run a script that prints a message from the terminal."),
        ("values", "Practice variables and basic types", "setup", [], "Write a script that reads values and formats a result."),
        ("control", "Practice conditions and loops", "values", [], "Solve three small problems using if statements and loops."),
        ("functions", "Write and test reusable functions", "control", [], "Implement a function with inputs, return value, and edge-case checks."),
    ]),
    ("ai", "Build a question-answering chatbot over my own notes", "Clarify privacy and data size before choosing hosted versus local inference.", [
        ("scope", "Choose data and privacy constraints", None, [], "Record file types, expected users, and whether data can leave the device."),
        ("ingest", "Load and split source notes", "scope", [], "Each text chunk retains its source filename and location."),
        ("retrieve", "Find relevant note chunks", "ingest", [], "A fixed query returns relevant source passages with citations."),
        ("answer", "Generate answers grounded in retrieved notes", "retrieve", [], "When evidence is missing, the chatbot says so instead of inventing an answer."),
    ]),
    ("research", "Complete a small machine learning research project", "Narrow the research question and evaluation before implementation.", [
        ("question", "Define a testable research question", None, [], "State hypothesis, scope, and a measurable outcome."),
        ("data", "Select and document a dataset", "question", [], "Record source, license, split strategy, and known limitations."),
        ("baseline", "Implement a simple baseline", "data", [], "A reproducible run saves predictions and metric values."),
        ("compare", "Run a controlled comparison", "baseline", [], "Change one planned factor and report results on a held-out split."),
    ]),
    ("business", "Plan a small online store", "Clarify product, market, fulfillment, and payment region before selecting providers.", [
        ("market", "Define customers and product scope", None, [], "Describe target customer, initial catalog, and sales region."),
        ("operations", "Map inventory and fulfillment", "market", [], "Document stock handling, shipping, returns, and support ownership."),
        ("checkout", "Specify checkout and payment needs", "market", [], "List currencies, payment methods, taxes, and required security controls."),
        ("launch", "Prepare a limited launch", "operations", ["checkout"], "Complete a test order and a documented rollback checklist."),
    ]),
]


def make_record(seed):
    category, goal, analysis, rows = seed
    tasks = []
    for key, title, parent, prereqs, criteria in rows:
        tasks.append({
            "id": f"{category}-{key}", "title": title,
            "description": criteria, "parent_id": f"{category}-{parent}" if parent else None,
            "prerequisites": [], "dependencies": [f"{category}-{d}" for d in prereqs],
            "difficulty": "beginner" if category == "learning" else "intermediate",
            "completion_criteria": criteria,
            "implementation_logic": "Complete prerequisites first; keep this step independently reviewable.",
            "learning_requirements": ["Basic computer use"] if category == "learning" else [],
            "instructions": [criteria], "children": []
        })
    output = {
        "goal_analysis": analysis,
        "clarifying_questions": ["What is your preferred platform and timeline?"] if category in ("web", "mobile", "business") else [],
        "requirements": [analysis], "major_components": [r[1] for r in rows], "tasks": tasks,
        "recommended_technologies": [],
    }
    return {"messages": [
        {"role": "user", "content": goal},
        {"role": "assistant", "content": json.dumps(output, ensure_ascii=False)},
    ]}


def main():
    rng = random.Random(33)
    records = [make_record(seed) for seed in SEEDS]
    rng.shuffle(records)
    # Tiny pilot: hold out entire examples by index; expand only after review.
    splits = {"train": records[:4], "validation": records[4:5], "test": records[5:]}
    for name, rows in splits.items():
        path = ROOT / "dataset" / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    (ROOT / "dataset" / "dataset_statistics.json").write_text(json.dumps({
        "origin": "synthetic, hand-authored seed plans; not human-verified",
        "seed": 33, "examples": {k: len(v) for k, v in splits.items()},
        "categories": [s[0] for s in SEEDS], "status": "pilot only; do not train until reviewed"
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
