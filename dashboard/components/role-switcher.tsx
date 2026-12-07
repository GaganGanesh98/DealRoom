"use client";
// Demo mode only: pick a role and the dashboard signs you in as that role.
// A native <select>: keyboard and screen-reader support come for free.
import { useTransition } from "react";
import { switchRole } from "@/app/actions";
import { DEMO_ROLES, roleLabel } from "@/lib/nav";

export function RoleSwitcher({ role }: { role: string }) {
  const [pending, startTransition] = useTransition();
  return (
    <label className="flex items-center gap-2 rounded-md border bg-background px-2.5 text-sm">
      <span className="size-2 rounded-full bg-warning" aria-hidden />
      <span className="text-muted-foreground">Demo role</span>
      <select value={role} disabled={pending} aria-label="Demo role"
        onChange={(e) => startTransition(() => switchRole(e.target.value))}
        className="h-9 bg-transparent font-medium focus:outline-none">
        {DEMO_ROLES.map((r) => <option key={r} value={r}>{roleLabel(r)}</option>)}
      </select>
    </label>
  );
}
