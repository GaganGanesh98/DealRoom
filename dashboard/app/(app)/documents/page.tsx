// Seller lawyer only: add documents to the data room and approve summaries.
import { FileCheck, HardDrive } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { SummaryReviews } from "@/components/documents/summary-reviews";
import { UploadPanel } from "@/components/documents/upload-panel";
import { EmptyState } from "@/components/empty-state";
import { currentUser, driveConfigured, getSummaryReviews } from "@/lib/api";
import { DOCUMENT_ROLES } from "@/lib/nav";

export default async function DocumentsPage() {
  const user = await currentUser();
  if (!user || !DOCUMENT_ROLES.includes(user.role)) notFound(); // the API would refuse anyway
  const [reviews, drive] = await Promise.all([getSummaryReviews(), driveConfigured()]);
  return (
    <div className="space-y-8">
      <section className="space-y-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Documents</h1>
          <p className="text-sm text-muted-foreground">
            Add documents to the data room. Every file starts as <strong>Never share</strong>: choose who may see
            each one before you upload. Files that would show buyers a secret or a copy of a confidential
            document are refused.
          </p>
        </div>
        <UploadPanel />
        {drive && (
          <Link href="/documents/drive"
            className="inline-flex items-center gap-2 rounded-md border bg-card px-3 py-2 text-sm hover:bg-muted">
            <HardDrive className="size-4" />Import from Google Drive
          </Link>
        )}
      </section>

      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-semibold">Summaries waiting for you</h2>
          <p className="text-sm text-muted-foreground">
            Buyers cannot see a summary-only document until you approve its summary.
          </p>
        </div>
        {reviews.length === 0 ? (
          <EmptyState icon={FileCheck} title="No summaries to review"
            description="Upload a document as Summary only and its summary shows up here." />
        ) : (
          <SummaryReviews items={reviews} />
        )}
      </section>
    </div>
  );
}
