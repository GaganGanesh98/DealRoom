"use client";
// Top bar: where you are, and the theme toggle. Search and the role switcher come later.
import { usePathname } from "next/navigation";
import { ThemeToggle } from "@/components/theme-toggle";
import { pageTitle } from "@/lib/nav";

export function Topbar() {
  const pathname = usePathname();
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b bg-card px-6">
      <p className="text-sm text-muted-foreground">
        Nordlicht Logistik GmbH / <span className="font-medium text-foreground">{pageTitle(pathname)}</span>
      </p>
      <div className="ml-auto">
        <ThemeToggle />
      </div>
    </header>
  );
}
