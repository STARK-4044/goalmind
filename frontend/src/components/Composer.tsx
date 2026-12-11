import { useEffect, useRef, useState } from "react";
import { Button, TextArea } from "@heroui/react";
import { ArrowUpIcon, StopIcon } from "./icons";

interface Props {
  loading: boolean;
  onSend: (text: string) => void;
  onStop: () => void;
  autoFocus?: boolean;
}

export function Composer({ loading, onSend, onStop, autoFocus }: Props) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  // Grow with the text, up to about 8 lines
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [value]);

  function submit() {
    const text = value.trim();
    if (!text || loading) return;
    onSend(text);
    setValue("");
  }

  return (
    <div className="mx-auto w-full max-w-3xl px-4 pb-3 sm:px-6">
      <form
        className="flex items-end gap-2 rounded-3xl border border-border bg-surface p-2 pl-4 shadow-sm focus-within:border-field-border-focus"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <TextArea
          ref={ref}
          aria-label="Describe your goal"
          placeholder="Describe a goal…"
          rows={1}
          maxLength={500}
          autoFocus={autoFocus}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
          className="max-h-[200px] min-h-0 flex-1 resize-none border-0 bg-transparent px-0 py-2 text-[15px] shadow-none outline-none focus:ring-0 focus-visible:ring-0"
        />
        {loading ? (
          <Button isIconOnly variant="primary" className="rounded-full" aria-label="Stop" onPress={onStop}>
            <StopIcon size={16} />
          </Button>
        ) : (
          <Button type="submit" isIconOnly variant="primary" className="rounded-full" aria-label="Send" isDisabled={!value.trim()}>
            <ArrowUpIcon size={18} />
          </Button>
        )}
      </form>
      <p className="mt-2 text-center text-xs text-muted">GoalMind can make mistakes. Check important plans before acting on them.</p>
    </div>
  );
}
