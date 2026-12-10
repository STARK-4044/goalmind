import { demoPlan } from "./demo";
import type { Plan, Settings, Task } from "./types";

export class ApiError extends Error {}

type Raw = Record<string, unknown>;

const str = (v: unknown) => (typeof v === "string" && v.trim() ? v.trim() : undefined);
const list = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);

/**
 * Turn either backend's plan JSON into one flat list of steps.
 * - GoalMind-small: tasks [{id, title, depends_on, done_when}]
 * - GoalMind-3B:    tasks with UUID ids, dependencies, completion_criteria, nested subtasks
 */
export function normalizePlan(raw: unknown, goal: string): Plan {
  const root = (raw && typeof raw === "object" ? raw : {}) as Raw;
  const body = ((root.plan ?? root.result ?? root.data ?? root) || {}) as Raw;

  const flat: { origId: string; title: string; deps: string[]; doneWhen?: string }[] = [];
  const walk = (items: unknown[]) => {
    for (const it of items) {
      if (!it || typeof it !== "object") continue;
      const t = it as Raw;
      const title = str(t.title) ?? str(t.name) ?? str(t.task) ?? str(t.description);
      if (title) {
        flat.push({
          origId: String(t.id ?? `t${flat.length + 1}`),
          title,
          deps: list(t.depends_on ?? t.dependencies).map(String),
          doneWhen: str(t.done_when) ?? str(t.completion_criteria) ?? str(t.acceptance_criteria),
        });
      }
      walk(list(t.subtasks ?? t.children ?? t.tasks));
    }
  };
  walk(list(body.tasks));

  // Renumber to t1..tN so dependencies read as "after step 2"
  const idMap = new Map(flat.map((f, i) => [f.origId, `t${i + 1}`]));
  const tasks: Task[] = flat.map((f, i) => ({
    id: `t${i + 1}`,
    title: f.title,
    doneWhen: f.doneWhen,
    dependsOn: f.deps.map((d) => idMap.get(d)).filter((d): d is string => !!d && d !== `t${i + 1}`),
  }));

  const analysisRaw = body.analysis;
  const analysis =
    str(analysisRaw) ??
    (analysisRaw && typeof analysisRaw === "object"
      ? str((analysisRaw as Raw).summary) ?? str((analysisRaw as Raw).overview)
      : undefined);

  const questions = list(body.questions ?? body.clarification_questions ?? body.clarifying_questions)
    .map((q) => (typeof q === "string" ? q : str((q as Raw)?.question)))
    .filter((q): q is string => !!q);

  return { goal: str(body.goal) ?? goal, analysis, questions, tasks };
}

export async function requestPlan(
  goal: string,
  settings: Settings,
  signal?: AbortSignal,
): Promise<{ plan: Plan; demo: boolean }> {
  if (settings.demoMode) {
    await new Promise((r, reject) => {
      const t = setTimeout(r, 900);
      signal?.addEventListener("abort", () => {
        clearTimeout(t);
        reject(new DOMException("Aborted", "AbortError"));
      });
    });
    return { plan: demoPlan(goal), demo: true };
  }

  const url = `${settings.serverUrl.replace(/\/+$/, "")}/api/goal/decompose`;
  let res: Response;
  try {
    res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": settings.apiKey },
      body: JSON.stringify({ goal, skill_level: settings.skillLevel }),
      signal,
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError(`Can't reach the GoalMind server${settings.serverUrl ? ` at ${settings.serverUrl}` : ""}. Is it running?`);
  }
  if (res.status === 401 || res.status === 403) throw new ApiError("The server rejected the API key. Check it in Settings.");
  if (res.status === 429) throw new ApiError("Too many requests. Wait a minute and try again.");
  if (!res.ok) {
    // FastAPI errors carry {"detail": ...}; a dev-proxy error (backend not running) does not
    const detail = await res
      .json()
      .then((j: Raw) => (typeof j?.detail === "string" ? j.detail : undefined))
      .catch(() => undefined);
    if (detail && /malformed/i.test(detail)) throw new ApiError("The model replied with malformed JSON. Try rephrasing the goal.");
    if (detail) throw new ApiError(`The server returned an error: ${detail}`);
    if (res.status >= 500 && !settings.serverUrl)
      throw new ApiError("Can't reach the GoalMind server on 127.0.0.1:8000. Start the backend, or turn on demo mode in Settings.");
    throw new ApiError(`The server returned an error (${res.status}).`);
  }

  const plan = normalizePlan(await res.json(), goal);
  if (!plan.tasks.length) throw new ApiError("The model replied, but the reply had no tasks.");
  return { plan, demo: false };
}

export function planToMarkdown(plan: Plan): string {
  const lines = [`# ${plan.goal}`, ""];
  if (plan.analysis) lines.push(plan.analysis, "");
  if (plan.questions.length) lines.push("## Questions", ...plan.questions.map((q) => `- ${q}`), "");
  lines.push("## Plan");
  plan.tasks.forEach((t, i) => {
    const after = t.dependsOn.length ? ` (after ${t.dependsOn.map((d) => d.slice(1)).join(", ")})` : "";
    lines.push(`${i + 1}. **${t.title}**${after}${t.doneWhen ? ` — done when: ${t.doneWhen}` : ""}`);
  });
  return lines.join("\n");
}
