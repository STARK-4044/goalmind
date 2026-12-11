import { useState } from "react";
import { Button, Chip, Tooltip } from "@heroui/react";
import { planToMarkdown } from "../lib/api";
import type { Plan } from "../lib/types";
import { CheckIcon, CopyIcon } from "./icons";

/** A plan written out as a plain chat reply: intro, numbered steps, then questions. */
export function PlanView({ plan, demo }: { plan: Plan; demo?: boolean }) {
  const [copied, setCopied] = useState(false);
  const stepNumber = (id: string) => plan.tasks.findIndex((t) => t.id === id) + 1;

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
    <div className="text-[15px] leading-7">
      {plan.analysis && <p className="mb-3">{plan.analysis}</p>}

      <p className="mb-2">Here's a plan in {plan.tasks.length} steps:</p>
      <ol className="mb-3 list-decimal space-y-2 pl-6 marker:text-muted">
        {plan.tasks.map((t) => {
          const after = t.dependsOn.map(stepNumber).filter(Boolean);
          return (
            <li key={t.id} className="pl-1">
              <span className="font-semibold">{t.title}</span>
              {after.length > 0 && (
                <span className="text-muted">
                  {" "}
                  (after step{after.length > 1 ? "s" : ""} {after.join(", ")})
                </span>
              )}
              {t.doneWhen && (
                <>
                  <br />
                  <span className="text-muted">Done when: {t.doneWhen}</span>
                </>
              )}
            </li>
          );
        })}
      </ol>

      {plan.questions.length > 0 && (
        <>
          <p className="mb-1">{plan.questions.length > 1 ? "A few questions" : "One question"} to sharpen the plan:</p>
          <ul className="mb-3 list-disc space-y-1 pl-6 marker:text-muted">
            {plan.questions.map((q) => (
              <li key={q} className="pl-1">
                {q}
              </li>
            ))}
          </ul>
        </>
      )}

      <div className="mt-1 flex items-center gap-2">
        <Tooltip delay={300}>
          <Button isIconOnly size="sm" variant="ghost" aria-label="Copy plan as Markdown" onPress={copy}>
            {copied ? <CheckIcon size={16} /> : <CopyIcon size={16} />}
          </Button>
          <Tooltip.Content>{copied ? "Copied" : "Copy"}</Tooltip.Content>
        </Tooltip>
        {demo && (
          <Chip size="sm" color="warning" variant="soft">
            Demo reply
          </Chip>
        )}
      </div>
    </div>
  );
}
