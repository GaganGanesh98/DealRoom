// The signed-in shell: sidebar on the left, top bar and page on the right.
// "(app)" is a route group: it shares this layout without adding to the URL.
import { redirect } from "next/navigation";
import { Sidebar } from "@/components/sidebar";
import { Topbar } from "@/components/topbar";
import { ApiError, currentUser, demoEnabled, getDashboard } from "@/lib/api";
import { waitingForRole } from "@/lib/view";

export const dynamic = "force-dynamic"; // per-user data, never cached

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const user = await currentUser();
  if (!user) redirect("/login");
  let view;
  try {
    view = await getDashboard();
  } catch (error) {
    if (error instanceof ApiError && error.status === 403) redirect("/signed-out?reason=forbidden");
    throw error;
  }
  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar side={view.side} pendingApprovals={waitingForRole(view.questions, user.role)} user={user} />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar demo={demoEnabled()} role={user.role} />
        <main className="flex-1 overflow-y-auto p-6">{children}</main>
      </div>
    </div>
  );
}
