"use client";
// Search in the top bar. Enter goes to /questions?q=..., keeping any status filter.
// ⌘K (Ctrl+K on Windows and Linux) or "/" focuses it from anywhere.
import { Search } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

export function SearchBox() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const input = useRef<HTMLInputElement>(null);
  const [value, setValue] = useState(params.get("q") ?? "");

  // Keep the box in step with the URL, e.g. after the back button.
  useEffect(() => setValue(params.get("q") ?? ""), [params]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const typing = event.target instanceof HTMLElement && event.target.closest("input, textarea");
      if ((event.key === "k" && (event.metaKey || event.ctrlKey)) || (event.key === "/" && !typing)) {
        event.preventDefault();
        input.current?.focus();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const next = new URLSearchParams(pathname === "/questions" ? params : undefined);
    if (value.trim()) next.set("q", value.trim());
    else next.delete("q");
    router.push(next.size ? `/questions?${next}` : "/questions");
  }

  return (
    <form role="search" onSubmit={submit} className="relative w-80">
      <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
      <input ref={input} value={value} onChange={(e) => setValue(e.target.value)} aria-label="Search questions"
        placeholder="Search questions or ids…"
        className="h-9 w-full rounded-md border bg-background pl-8 pr-12 text-sm focus:outline-none focus:ring-2 focus:ring-accent/50" />
      <kbd className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 rounded border px-1.5 text-[11px] text-muted-foreground">⌘K</kbd>
    </form>
  );
}
