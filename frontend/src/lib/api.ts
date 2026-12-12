import { demoPlan } from "./demo";
import { accessToken } from "./supabase";
import type { Message, Plan, Settings, Task } from "./types";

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
          deps: list(t.depends_on ?? t.dependsOn ?? t.dependencies).map(String),
          doneWhen: str(t.done_when) ?? str(t.doneWhen) ?? str(t.completion_criteria) ?? str(t.acceptance_criteria),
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

/** One earlier chat turn, in the form the model was trained on (assistant turns are JSON). */
export interface Turn {
  role: "user" | "assistant";
  content: string;
}

/** The plan in the model's own JSON format, so it can be sent back as chat history. */
export function planToModelJson(plan: Plan): string {
  return JSON.stringify({
    goal: plan.goal,
    analysis: plan.analysis ?? "",
    questions: plan.questions,
    tasks: plan.tasks.map((t) => ({ id: t.id, title: t.title, depends_on: t.dependsOn, done_when: t.doneWhen ?? "" })),
  });
}

/** The previous exchange (user message + GoalMind's answer), so follow-ups like "add a login step" have context. */
export function historyFor(messages: Message[]): Turn[] {
  // Prefer the latest plan exchange: the model was trained on follow-ups that
  // come right after a plan, so "ok next" still needs the plan to answer well.
  const ok = (m: Message) => m.role === "assistant" && !m.error;
  let i = messages.map((m) => ok(m) && !!m.plan).lastIndexOf(true);
  if (i < 0) i = messages.map(ok).lastIndexOf(true);
  if (i < 1 || messages[i - 1].role !== "user") return [];
  const a = messages[i];
  const content = a.plan ? planToModelJson(a.plan) : JSON.stringify({ reply: a.text });
  if (content.length > 6000) return [];
  return [
    { role: "user", content: messages[i - 1].text },
    { role: "assistant", content },
  ];
}

export async function requestPlan(
  goal: string,
  settings: Settings,
  signal?: AbortSignal,
  history: Turn[] = [],
): Promise<{ plan?: Plan; reply?: string; demo: boolean }> {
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
  const token = await accessToken();
  if (!token) throw new ApiError("Your session has ended. Sign in again.");
  let res: Response;
  try {
    res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ goal, skill_level: settings.skillLevel, history }),
      signal,
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError(`Can't reach the GoalMind server${settings.serverUrl ? ` at ${settings.serverUrl}` : ""}. Is it running?`);
  }
  if (res.status === 401 || res.status === 403) throw new ApiError("Your session has expired or isn't valid. Sign out and sign in again.");
  if (res.status === 422) throw new ApiError("Goals must be between 3 and 500 characters.");
  if (res.status === 429) throw new ApiError("Too many requests. Wait a minute and try again.");
  if (!res.ok) {
    // FastAPI errors carry {"detail": ...}; a dev-proxy error (backend not running) does not
    const detail = await res
      .json()
      .then((j: Raw) => (typeof j?.detail === "string" ? j.detail : undefined))
      .catch(() => undefined);
    if (detail && /malformed/i.test(detail))
      throw new ApiError(
        "GoalMind couldn't make a sensible plan for this goal. It works best for apps and websites, learning a skill, AI/ML projects, research, starting a business, IoT builds and events.",
      );
    if (detail) throw new ApiError(`The server returned an error: ${detail}`);
    if (res.status >= 500 && !settings.serverUrl)
      throw new ApiError("Can't reach the GoalMind server on 127.0.0.1:8000. Start the backend, or turn on demo mode in Settings.");
    throw new ApiError(`The server returned an error (${res.status}).`);
  }

  const data = await res.json();
  // v2 models answer non-goals ("explain…", "give me the code") with a short text reply
  if (data?.type === "reply" && typeof data.reply === "string") return { reply: data.reply, demo: false };
  const plan = normalizePlan(data, goal);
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
