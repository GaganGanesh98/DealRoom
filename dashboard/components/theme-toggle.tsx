"use client";
// Switches between light and dark. next-themes stores the choice in localStorage.
import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { Button } from "@/components/ui/button";

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  const next = resolvedTheme === "dark" ? "light" : "dark";
  return (
    <Button variant="outline" size="icon" aria-label={`Switch to ${next} mode`} onClick={() => setTheme(next)}>
      {/* Both icons render; CSS shows the right one, so there is no flash before hydration. */}
      <Sun className="hidden dark:block" />
      <Moon className="dark:hidden" />
    </Button>
  );
}
