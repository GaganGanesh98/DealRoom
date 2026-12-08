// One colour per workflow state, used everywhere a status is shown.
import { Badge } from "@/components/ui/badge";
import type { Status } from "@/lib/types";
import { STATUS_LABEL } from "@/lib/view";

const VARIANT = { open: "neutral", in_review: "warning", answered: "success" } as const;

export function StatusBadge({ status, overdue = false }: { status: Status; overdue?: boolean }) {
  return (
    <span className="inline-flex gap-1">
      <Badge variant={VARIANT[status]}>{STATUS_LABEL[status]}</Badge>
      {overdue && <Badge variant="danger">Overdue</Badge>}
    </span>
  );
}
