// Import from Google Drive. Without a session: a button that starts Google's sign-in.
// With one (Google sent the browser back here): browse and import.
import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { connectDrive } from "@/app/actions";
import { DriveBrowser } from "@/components/documents/drive-browser";
import { Button } from "@/components/ui/button";
import { currentUser, driveConfigured } from "@/lib/api";
import { DOCUMENT_ROLES } from "@/lib/nav";

const ERRORS: Record<string, string> = {
  cancelled: "Google sign-in was cancelled.",
  signin: "Google sign-in failed. Try again.",
  setup: "Google Drive import is not set up on the server.",
  forbidden: "Drive import is switched off for this account.",
};

type Props = { searchParams: Promise<{ session?: string; error?: string }> };

export default async function DrivePage({ searchParams }: Props) {
  const user = await currentUser();
  if (!user || !DOCUMENT_ROLES.includes(user.role)) notFound();
  const { session, error } = await searchParams;
  const configured = await driveConfigured();
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <Link href="/documents" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
          <ArrowLeft className="size-3" />Documents
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight">Import from Google Drive</h1>
        <p className="text-sm text-muted-foreground">
          Read-only access. Files are copied into the data room and checked like uploads; nothing is changed in Drive.
        </p>
      </div>
      {error && <p role="alert" className="rounded-md border border-danger/40 bg-danger-muted p-3 text-sm text-danger">{ERRORS[error] ?? "Something went wrong."}</p>}
      {!configured ? (
        <p className="text-sm text-muted-foreground">{ERRORS.setup} See docs/google_drive.md.</p>
      ) : session ? (
        <DriveBrowser session={session} />
      ) : (
        <form action={connectDrive}><Button type="submit">Connect Google Drive</Button></form>
      )}
    </div>
  );
}
