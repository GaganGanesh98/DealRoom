// Left column of the approvals workspace: the queue. Clicking a row selects it.
import { Badge } from "@/components/ui/badge";
import type { PendingAnswer } from "@/lib/types";
import { cn } from "@/lib/utils";

type Props = { items: PendingAnswer[]; selectedId: string; onSelect: (id: string) => void };

export function ApprovalList({ items, selectedId, onSelect }: Props) {
  return (
    <ul className="divide-y" aria-label="Answers waiting for approval">
      {items.map((item) => {
        const selected = item.question_id === selectedId;
        return (
          <li key={item.question_id}>
            <button
              onClick={() => onSelect(item.question_id)}
              aria-current={selected ? "true" : undefined}
              className={cn(
                "flex w-full flex-col gap-1.5 px-4 py-3 text-left hover:bg-muted/60",
                selected && "bg-muted shadow-[inset_3px_0_0_var(--accent)]",
              )}>
              <span className="font-mono text-xs text-muted-foreground">{item.question_id}</span>
              <span className="text-sm leading-snug">{item.question}</span>
              <span className="flex flex-wrap gap-1">
                {item.reasons.map((r) => <Badge key={r} variant="warning">{r}</Badge>)}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
