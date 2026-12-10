import { useEffect, useRef } from "react";
import { Alert, Button, Spinner } from "@heroui/react";
import type { Message } from "../lib/types";
import { LogoMark, RetryIcon } from "./icons";
import { PlanView } from "./PlanView";

interface Props {
  messages: Message[];
  loading: boolean;
  onRetry: () => void;
}

export function MessageList({ messages, loading, onRetry }: Props) {
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, loading]);

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-4 py-6 sm:px-6">
      {messages.map((m, i) =>
        m.role === "user" ? (
          <div key={m.id} className="flex justify-end">
            <div className="max-w-[85%] rounded-3xl bg-default px-4 py-2.5 text-[15px] leading-relaxed whitespace-pre-wrap">
              {m.text}
            </div>
          </div>
        ) : (
          <div key={m.id} className="flex gap-3">
            <LogoMark size={28} className="mt-0.5 shrink-0" />
            <div className="min-w-0 flex-1">
              {m.plan ? (
                <PlanView plan={m.plan} demo={m.demo} />
              ) : m.error ? (
                <Alert status="danger">
                  <Alert.Indicator />
                  <Alert.Content>
                    <Alert.Title>Couldn't make a plan</Alert.Title>
                    <Alert.Description>{m.error}</Alert.Description>
                  </Alert.Content>
                  {i === messages.length - 1 && (
                    <Button size="sm" variant="secondary" onPress={onRetry}>
                      <RetryIcon size={15} /> Retry
                    </Button>
                  )}
                </Alert>
              ) : (
                <p className="text-[15px] leading-relaxed whitespace-pre-wrap">{m.text}</p>
              )}
            </div>
          </div>
        ),
      )}

      {loading && (
        <div className="flex items-center gap-3">
          <LogoMark size={28} className="shrink-0" />
          <div className="flex items-center gap-2 text-sm text-muted">
            <Spinner size="sm" color="current" /> Planning…
          </div>
        </div>
      )}
      <div ref={endRef} />
    </div>
  );
}
