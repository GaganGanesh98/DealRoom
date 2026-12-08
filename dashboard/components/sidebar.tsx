"use client";
// Left navigation. A client component only because it highlights the current page,
// which needs usePathname(); the data (side, counts, user) comes from the server layout.
import { CheckSquare, FileUp, LayoutDashboard, LogOut, MessageSquareText, MessagesSquare } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { signOut } from "@/app/actions";
import { cn } from "@/lib/utils";
import { navItems, roleLabel, type NavItem, type Side } from "@/lib/nav";

const ICONS: Record<NavItem["icon"], React.ElementType> = {
  overview: LayoutDashboard,
  approvals: CheckSquare,
  answers: MessageSquareText,
  questions: MessagesSquare,
  documents: FileUp,
};

type Props = { side: Side; pendingApprovals: number; user: { name: string; role: string } };

export function Sidebar({ side, pendingApprovals, user }: Props) {
  const pathname = usePathname();
  return (
    <aside className="flex w-60 shrink-0 flex-col border-r bg-card p-3">
      <div className="flex items-center gap-3 px-2 pb-5 pt-1">
        <div className="grid size-8 place-items-center rounded-md bg-primary font-bold text-primary-foreground">N</div>
        <div className="leading-tight">
          <p className="text-sm font-semibold">Project Nordlicht</p>
          <p className="text-xs text-muted-foreground">{side === "seller" ? "Seller" : "Buyer"} workspace</p>
        </div>
      </div>

      <nav className="flex flex-col gap-1">
        {navItems(side, user.role).map((item) => {
          const Icon = ICONS[item.icon];
          const active = pathname === item.href;
          return (
            <Link key={item.href} href={item.href} aria-current={active ? "page" : undefined}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm text-muted-foreground hover:bg-muted hover:text-foreground",
                active && "bg-muted font-medium text-foreground",
              )}>
              <Icon className="size-4" />
              {item.label}
              {item.icon === "approvals" && pendingApprovals > 0 && (
                <span className="ml-auto rounded-full bg-warning-muted px-2 text-xs font-semibold text-warning">
                  {pendingApprovals}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto flex items-center gap-3 rounded-lg border p-3">
        <div className="grid size-8 place-items-center rounded-full bg-muted text-xs font-semibold uppercase">
          {user.name.slice(0, 2)}
        </div>
        <div className="min-w-0 flex-1 leading-tight">
          <p className="truncate text-sm font-medium">{user.name}</p>
          <p className="text-xs text-muted-foreground">{roleLabel(user.role)}</p>
        </div>
        <form action={signOut}>
          <button aria-label="Sign out" className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground">
            <LogOut className="size-4" />
          </button>
        </form>
      </div>
    </aside>
  );
}
