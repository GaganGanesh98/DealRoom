// The result badge on one file row, shared by the upload page and the Drive import.
import { Loader2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { AccessLevel } from "@/lib/types";

export type RowState =
  | { kind: "ready" }
  | { kind: "skipped"; why: string }
  | { kind: "uploading" }
  | { kind: "done"; documentId: string; visible: boolean }
  | { kind: "failed"; why: string };

export function RowStatus({ state, level }: { state: RowState; level: AccessLevel }) {
  if (state.kind === "ready") return <Badge>Ready</Badge>;
  if (state.kind === "uploading") return <Badge><Loader2 className="size-3 animate-spin" />Uploading</Badge>;
  if (state.kind === "done") {
    const note = state.visible ? "visible to buyers" : level === "summary_only" ? "summary waiting for you" : "seller only";
    return <Badge variant={state.visible || level === "never_share" ? "success" : "warning"}>{state.documentId} · {note}</Badge>;
  }
  return (
    <Badge variant={state.kind === "skipped" ? "neutral" : "danger"} className="max-w-md whitespace-normal text-left">
      {state.why}
    </Badge>
  );
}
