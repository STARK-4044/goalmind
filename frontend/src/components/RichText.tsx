import { useState } from "react";
import { Button } from "@heroui/react";
import { CheckIcon, CopyIcon } from "./icons";

/** Reply text with ```code``` blocks shown as code. Everything else stays plain text. */
export function RichText({ text }: { text: string }) {
  const parts = text.split(/```([a-zA-Z]*)[ \t]*\n?([\s\S]*?)```/g);
  // split() with 2 capture groups yields [text, lang, code, text, lang, code, ..., text]
  const nodes = [];
  for (let i = 0; i < parts.length; i += 3) {
    const prose = parts[i].trim();
    if (prose) {
      nodes.push(
        <p key={`t${i}`} className="whitespace-pre-wrap">
          {prose}
        </p>,
      );
    }
    if (i + 2 < parts.length) nodes.push(<CodeBlock key={`c${i}`} lang={parts[i + 1]} code={parts[i + 2].replace(/\n$/, "")} />);
  }
  return <div className="flex flex-col gap-3 text-[15px] leading-7">{nodes}</div>;
}

function CodeBlock({ lang, code }: { lang: string; code: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard can be blocked outside secure contexts
    }
  }
  return (
    <div className="overflow-hidden rounded-xl border border-border bg-background-secondary">
      <div className="flex items-center justify-between border-b border-border px-3 py-1 text-xs text-muted">
        <span>{lang || "output"}</span>
        <Button size="sm" variant="ghost" className="h-7 gap-1 px-2 text-xs" onPress={copy} aria-label="Copy code">
          {copied ? <CheckIcon size={14} /> : <CopyIcon size={14} />}
          {copied ? "Copied" : "Copy"}
        </Button>
      </div>
      <pre className="overflow-x-auto px-4 py-3 font-mono text-[13px] leading-6">
        <code>{code}</code>
      </pre>
    </div>
  );
}
