// Buyer only: answers the seller has released.
import { MessageSquareText } from "lucide-react";
import { notFound } from "next/navigation";
import { Citations } from "@/components/citations";
import { EmptyState } from "@/components/empty-state";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { getAnswers, getDashboard } from "@/lib/api";

export default async function AnswersPage() {
  const view = await getDashboard();
  if (view.side !== "buyer") notFound();
  const answers = await getAnswers(); // reading marks new answers as delivered (audited)
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Answers</h1>
        <p className="text-sm text-muted-foreground">Released by the seller, with the documents each answer cites.</p>
      </div>
      {answers.length === 0 ? (
        <EmptyState icon={MessageSquareText} title="No answers released yet"
          description="Answers appear here once the seller has approved them." />
      ) : (
        <div className="space-y-3">
          {answers.map((a) => (
            <Card key={a.question_id}>
              <CardHeader>
                <p className="font-mono text-xs text-muted-foreground">{a.question_id}</p>
                <p className="font-medium">{a.question}</p>
              </CardHeader>
              <CardContent className="space-y-3">
                <p className="leading-relaxed">{a.answer}</p>
                <Citations ids={a.citations} answer={a.answer} />
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
