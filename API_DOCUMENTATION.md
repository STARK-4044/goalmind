# API documentation

Run only after completing model download, adapter training, and GPU inference validation. All routes except `/health` require `X-API-Key`; configure a long random `GOALMIND_API_KEY` and do not expose an unreviewed development server publicly.

Start locally with `uvicorn backend.main:app --host 127.0.0.1 --port 8000` from the project directory. Set `GOALMIND_BASE`, `GOALMIND_ADAPTER`, and `GOALMIND_API_KEY` in the environment first. Requests are limited to 30 per client IP per rolling minute in this single-process development implementation.

## Endpoints

- `GET /health`: reports whether base weights and adapter paths exist; does not prove inference works.
- `POST /api/goal/analyze`: goal and skill level; returns structured analysis and questions.
- `POST /api/goal/decompose`: goal, skill level, and optional existing plan.
- `POST /api/task/breakdown`: goal, task object, and skill level.
- `POST /api/task/explain`: goal, task object, and skill level.
- `POST /api/plan/roadmap`: goal and skill level.
- `POST /api/plan/next-step`: goal, skill level, and required current plan.

Example request:

```http
POST /api/goal/decompose
X-API-Key: <configured key>
Content-Type: application/json

{"goal":"Build a to-do list application","skill_level":"beginner"}
```

The response is model-generated JSON with analysis, clarification questions, requirements, components, and tasks. The API assigns deterministic UUID5 task IDs from the goal and hierarchy. This first version does not persist plans or guarantee semantic correctness of model dependencies.
