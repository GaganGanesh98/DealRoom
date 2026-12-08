// The sidebar entries per side of the deal. Pure data, unit-tested in nav.test.ts.
export type Side = "buyer" | "seller";
export type NavItem = {
  href: string;
  label: string;
  icon: "overview" | "approvals" | "questions" | "answers" | "documents";
};

/** Roles that manage the data room: upload documents and review summaries (api/auth.py). */
export const DOCUMENT_ROLES = ["seller_lawyer"];

export function navItems(side: Side, role = ""): NavItem[] {
  const items: NavItem[] = [{ href: "/", label: "Overview", icon: "overview" }];
  if (side === "seller") items.push({ href: "/approvals", label: "Approvals", icon: "approvals" });
  if (side === "buyer") items.push({ href: "/answers", label: "Answers", icon: "answers" });
  items.push({ href: "/questions", label: "Questions", icon: "questions" });
  if (DOCUMENT_ROLES.includes(role)) items.push({ href: "/documents", label: "Documents", icon: "documents" });
  return items;
}

/** The page title for the top bar, from the current path. */
export function pageTitle(pathname: string): string {
  const all = [...navItems("seller", DOCUMENT_ROLES[0]), ...navItems("buyer")];
  // Exact match first, then the section a sub-page belongs to (/documents/drive -> Documents).
  const match = all.find((item) => item.href === pathname)
    ?? all.find((item) => item.href !== "/" && pathname.startsWith(`${item.href}/`));
  return match?.label ?? "Overview";
}

/** "seller_cfo" -> "Seller CFO", for the user card. */
export function roleLabel(role: string): string {
  return role
    .split("_")
    .map((word) => (word === "cfo" ? "CFO" : word[0].toUpperCase() + word.slice(1)))
    .join(" ");
}

/** The roles a demo visitor can switch between (not admin). Mirrors api/demo.py. */
export const DEMO_ROLES = ["buyer_analyst", "buyer_partner", "seller_lawyer", "seller_cfo"] as const;

export function isDemoRole(role: string): role is (typeof DEMO_ROLES)[number] {
  return (DEMO_ROLES as readonly string[]).includes(role);
}
