// Document ids an answer cites, as small chips. Clicking one opens the document in a later step.
import { FileText } from "lucide-react";

export function Citations({ ids }: { ids: string[] }) {
  if (ids.length === 0) return <span className="text-xs text-muted-foreground">No sources cited</span>;
  return (
    <span className="inline-flex flex-wrap gap-1">
      {ids.map((id) => (
        <span key={id} className="inline-flex items-center gap-1 rounded border bg-muted px-1.5 font-mono text-xs text-accent">
          <FileText className="size-3" />{id}
        </span>
      ))}
    </span>
  );
}
