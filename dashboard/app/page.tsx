import { redirect } from "next/navigation";
import { ApiError, getAnswers, getApprovals, getDashboard } from "@/lib/api";
import type { PendingAnswer, ReleasedAnswer } from "@/lib/types";
import { byUrgency, formatAge, STATUS_LABEL } from "@/lib/view";
import { decideAnswer, signOut } from "./actions";

export const dynamic = "force-dynamic"; // per-user data, never cached

export default async function DashboardPage() {
  let view;
  try {
    view = await getDashboard();
  } catch (error) {
    if (error instanceof ApiError && (error.status === 401 || error.status === 403)) redirect("/login");
    throw error;
  }
  const approvals: PendingAnswer[] = view.side === "seller" ? await getApprovals() : [];
  const answers: ReleasedAnswer[] = view.side === "buyer" ? await getAnswers() : [];

  return (
    <div className="space-y-8">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">
          Deal room: {view.side === "buyer" ? "buyer" : "seller"} view
        </h1>
        <form action={signOut}><button className="text-sm underline">Sign out</button></form>
      </header>

      <section className="grid grid-cols-4 gap-4">
        <Tile label="Open" value={view.counts.open} />
        <Tile label="In review" value={view.counts.in_review} />
        <Tile label="Answered" value={view.counts.answered} />
        <Tile label={`Overdue (> ${view.sla_hours} h)`} value={view.counts.overdue} alert />
      </section>

      {view.side === "seller" && (
        <section className="space-y-3">
          <h2 className="text-lg font-semibold">Waiting for your approval</h2>
          {approvals.length === 0 && <p className="text-sm text-slate-600">Nothing waiting for your role.</p>}
          {approvals.map((a) => (
            <article key={a.question_id} className="space-y-2 rounded-lg bg-white p-4 shadow">
              <p className="text-sm text-slate-500">{a.question_id}: {a.question}</p>
              <p>{a.draft}</p>
              <p className="text-xs text-slate-500">
                Sources: {a.citations.join(", ") || "none"}. Held because: {a.reasons.join("; ")}
              </p>
              <form action={decideAnswer} className="flex gap-2">
                <input type="hidden" name="question_id" value={a.question_id} />
                <button name="approve" value="true" className="rounded bg-emerald-700 px-3 py-1 text-white">Approve</button>
                <button name="approve" value="false" className="rounded bg-rose-700 px-3 py-1 text-white">Reject</button>
              </form>
            </article>
          ))}
        </section>
      )}

      {view.side === "buyer" && (
        <section className="space-y-3">
          <h2 className="text-lg font-semibold">Answers</h2>
          {answers.length === 0 && <p className="text-sm text-slate-600">No answers released yet.</p>}
          {answers.map((a) => (
            <article key={a.question_id} className="space-y-1 rounded-lg bg-white p-4 shadow">
              <p className="text-sm text-slate-500">{a.question_id}: {a.question}</p>
              <p>{a.answer}</p>
              <p className="text-xs text-slate-500">Sources: {a.citations.join(", ") || "none"}</p>
            </article>
          ))}
        </section>
      )}

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">All questions</h2>
        <table className="w-full rounded-lg bg-white text-left text-sm shadow">
          <thead className="border-b text-slate-500">
            <tr><th className="p-3">Id</th><th>Question</th><th>Status</th><th>Age</th>
              {view.side === "seller" && <th>Waiting for</th>}</tr>
          </thead>
          <tbody>
            {byUrgency(view.questions).map((q) => (
              <tr key={q.question_id} className={`border-b last:border-0 ${q.overdue ? "bg-rose-50" : ""}`}>
                <td className="p-3 font-mono text-xs">{q.question_id}</td>
                <td>{q.question}</td>
                <td>{STATUS_LABEL[q.status]}{q.overdue && <span className="ml-2 text-rose-700">overdue</span>}</td>
                <td>{formatAge(q.age_hours)}</td>
                {view.side === "seller" && <td>{q.waiting_for.join(", ")}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}

function Tile({ label, value, alert = false }: { label: string; value: number; alert?: boolean }) {
  return (
    <div className={`rounded-lg p-4 shadow ${alert && value > 0 ? "bg-rose-100" : "bg-white"}`}>
      <p className="text-sm text-slate-600">{label}</p>
      <p className="text-3xl font-semibold">{value}</p>
    </div>
  );
}
