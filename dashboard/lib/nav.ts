// The sidebar entries per side of the deal. Pure data, unit-tested in nav.test.ts.
export type Side = "buyer" | "seller";
export type NavItem = { href: string; label: string; icon: "overview" | "approvals" | "questions" | "answers" };

export function navItems(side: Side): NavItem[] {
  const items: NavItem[] = [{ href: "/", label: "Overview", icon: "overview" }];
  if (side === "seller") items.push({ href: "/approvals", label: "Approvals", icon: "approvals" });
  if (side === "buyer") items.push({ href: "/answers", label: "Answers", icon: "answers" });
  items.push({ href: "/questions", label: "Questions", icon: "questions" });
  return items;
}

/** The page title for the top bar, from the current path. */
export function pageTitle(pathname: string): string {
  const all = [...navItems("seller"), ...navItems("buyer")];
  return all.find((item) => item.href === pathname)?.label ?? "Overview";
}

/** "seller_cfo" -> "Seller CFO", for the user card. */
export function roleLabel(role: string): string {
  return role
    .split("_")
    .map((word) => (word === "cfo" ? "CFO" : word[0].toUpperCase() + word.slice(1)))
    .join(" ");
}
