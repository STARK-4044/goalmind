import { useState } from "react";
import { Button, Chip, Tooltip } from "@heroui/react";
import { planToMarkdown } from "../lib/api";
import type { Plan } from "../lib/types";
import { CheckIcon, CopyIcon } from "./icons";

export function PlanView({ plan, demo }: { plan: Plan; demo?: boolean }) {
  const [copied, setCopied] = useState(false);
  const indexOf = (id: string) => plan.tasks.findIndex((t) => t.id === id) + 1;

  async function copy() {
    try {
      await navigator.clipboard.writeText(planToMarkdown(plan));
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard can be blocked outside secure contexts; nothing else to do
    }
  }

  return (
    <div className="flex flex-col gap-4 text-[15px] leading-relaxed">
      {plan.analysis && <p>{plan.analysis}</p>}

      {plan.questions.length > 0 && (
        <div className="rounded-xl border border-border bg-background-secondary px-4 py-3">
          <p className="mb-1 text-sm font-medium">Questions to sharpen the plan</p>
          <ul className="list-disc space-y-0.5 pl-5 text-sm text-muted">
            {plan.questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ul>
        </div>
      )}

      <ol className="flex flex-col gap-2">
        {plan.tasks.map((t, i) => (
          <li key={t.id} className="flex gap-3 rounded-xl border border-border bg-surface px-4 py-3">
            <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-default text-xs font-semibold">
              {i + 1}
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{t.title}</span>
                {t.dependsOn.length > 0 && (
                  <Chip size="sm" variant="soft">
                    after {t.dependsOn.map(indexOf).filter(Boolean).join(", ")}
                  </Chip>
                )}
              </div>
              {t.doneWhen && <p className="mt-0.5 text-sm text-muted">Done when: {t.doneWhen}</p>}
            </div>
          </li>
        ))}
      </ol>

      <div className="flex items-center gap-2">
        <Tooltip delay={300}>
          <Button isIconOnly size="sm" variant="ghost" aria-label="Copy plan as Markdown" onPress={copy}>
            {copied ? <CheckIcon size={16} /> : <CopyIcon size={16} />}
          </Button>
          <Tooltip.Content>{copied ? "Copied" : "Copy as Markdown"}</Tooltip.Content>
        </Tooltip>
        {demo && (
          <Chip size="sm" color="warning" variant="soft">
            Demo reply — backend not connected
          </Chip>
        )}
      </div>
    </div>
  );
}
