"use client";
// The audit trail of one question as a vertical timeline. Read from the append-only
// audit_log table through the API, so it shows exactly what was recorded.
import { useEffect, useState } from "react";
import { loadTrail } from "@/app/actions";
import { Skeleton } from "@/components/ui/skeleton";
import { describe, formatTime, type Tone, type TimelineItem } from "@/lib/trail";
import { cn } from "@/lib/utils";

const DOT: Record<Tone, string> = {
  info: "border-accent",
  neutral: "border-muted-foreground",
  warning: "border-warning bg-warning-muted",
  success: "border-success bg-success-muted",
  danger: "border-danger bg-danger-muted",
};

type State = { status: "loading" } | { status: "error"; error: string } | { status: "ready"; items: TimelineItem[] };

export function AuditTimeline({ questionId }: { questionId: string }) {
  const [state, setState] = useState<State>({ status: "loading" });

  useEffect(() => {
    let current = true;
    setState({ status: "loading" });
    loadTrail(questionId).then((result) => {
      if (!current) return;
      setState(result.ok ? { status: "ready", items: result.entries.map(describe) } : { status: "error", error: result.error });
    });
    return () => { current = false; };
  }, [questionId]);

  return (
    <section aria-label="Audit trail" className="space-y-4">
      <h3 className="text-sm font-semibold">Audit trail</h3>
      {state.status === "loading" && <div className="space-y-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-10" />)}</div>}
      {state.status === "error" && <p className="text-sm text-danger">{state.error}</p>}
      {state.status === "ready" && (
        <ol>
          {state.items.map((item, index) => (
            <li key={index} className="relative flex gap-3 pb-5 last:pb-0">
              {/* the vertical line joining one dot to the next */}
              {index < state.items.length - 1 && <span className="absolute left-[6px] top-4 h-full w-px bg-border" />}
              <span className={cn("mt-1 size-3.5 shrink-0 rounded-full border-2 bg-card", DOT[item.tone])} />
              <div className="min-w-0">
                <p className="text-sm font-medium">{item.title}</p>
                <p className="text-xs text-muted-foreground">{item.detail} · {formatTime(item.at)}</p>
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
