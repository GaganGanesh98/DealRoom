// What a list shows when it has nothing in it: an icon, a title and one line of help,
// instead of a bare "no data".
import { Inbox } from "lucide-react";

type Props = { title: string; description: string; icon?: React.ElementType };

export function EmptyState({ title, description, icon: Icon = Inbox }: Props) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed px-6 py-12 text-center">
      <Icon className="size-8 text-muted-foreground" />
      <p className="font-medium">{title}</p>
      <p className="max-w-sm text-sm text-muted-foreground">{description}</p>
    </div>
  );
}
