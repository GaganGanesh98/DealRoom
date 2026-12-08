"use client";
// Top bar: where you are, search, and the theme toggle.
import { usePathname } from "next/navigation";
import { Suspense } from "react";
import { SearchBox } from "@/components/search-box";
import { ThemeToggle } from "@/components/theme-toggle";
import { pageTitle } from "@/lib/nav";

export function Topbar() {
  const pathname = usePathname();
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b bg-card px-6">
      <p className="text-sm text-muted-foreground">
        Nordlicht Logistik GmbH / <span className="font-medium text-foreground">{pageTitle(pathname)}</span>
      </p>
      <div className="ml-auto flex items-center gap-2">
        {/* useSearchParams needs a Suspense boundary in Next.js 15 */}
        <Suspense><SearchBox /></Suspense>
        <ThemeToggle />
      </div>
    </header>
  );
}
