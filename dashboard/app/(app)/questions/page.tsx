// Every question in the deal, most urgent first.
import { QuestionsTable } from "@/components/questions-table";
import { getDashboard } from "@/lib/api";

export default async function QuestionsPage() {
  const view = await getDashboard();
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Questions</h1>
        <p className="text-sm text-muted-foreground">{view.questions.length} questions, overdue and oldest first.</p>
      </div>
      <QuestionsTable view={view} />
    </div>
  );
}
