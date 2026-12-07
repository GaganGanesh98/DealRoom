"use client";
// Split view: the queue on the left, the selected answer on the right.
// key={question_id} on the detail gives each answer fresh state (draft, reason),
// so edits to one answer never leak into the next.
import { useState } from "react";
import { Card } from "@/components/ui/card";
import { pickSelected } from "@/lib/approvals";
import type { PendingAnswer } from "@/lib/types";
import { ApprovalDetail } from "./approval-detail";
import { ApprovalList } from "./approval-list";

export function ApprovalsWorkspace({ items }: { items: PendingAnswer[] }) {
  const [selectedId, setSelectedId] = useState<string>();
  const selected = pickSelected(items, selectedId);
  if (!selected) return null; // the page shows the empty state before we get here

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(280px,340px)_1fr]">
      {/* The queue scrolls on its own, so the selected answer and its buttons stay in view. */}
      <Card className="flex h-fit flex-col overflow-hidden lg:max-h-[calc(100vh-13rem)]">
        <p className="border-b px-4 py-3 text-sm font-medium">Waiting for you · {items.length}</p>
        <div className="overflow-y-auto">
          <ApprovalList items={items} selectedId={selected.question_id} onSelect={setSelectedId} />
        </div>
      </Card>
      <Card className="h-fit">
        <ApprovalDetail key={selected.question_id} item={selected} />
      </Card>
    </div>
  );
}
