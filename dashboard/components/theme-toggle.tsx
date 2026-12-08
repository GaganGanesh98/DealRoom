"use client";
// Switches between light and dark. next-themes stores the choice in localStorage.
//
// The server cannot know the visitor's theme, so nothing rendered here may depend on it:
// the label is fixed, the theme is read only when the button is clicked, and CSS picks
// which icon shows. Otherwise the server HTML and the first client render differ
// (a hydration mismatch).
import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { Button } from "@/components/ui/button";

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  return (
    <Button variant="outline" size="icon" aria-label="Toggle dark mode" title="Toggle dark mode"
      onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}>
      <Sun className="hidden dark:block" />
      <Moon className="dark:hidden" />
    </Button>
  );
}
