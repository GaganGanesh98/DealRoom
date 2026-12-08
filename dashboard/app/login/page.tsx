import { KeyRound } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { TOKEN_MESSAGES } from "@/lib/token";
import { signIn } from "../actions";

type Props = { searchParams: Promise<{ error?: string }> };

export default async function LoginPage({ searchParams }: Props) {
  const { error } = await searchParams;
  const message = error ? TOKEN_MESSAGES[error as keyof typeof TOKEN_MESSAGES] : undefined;
  return (
    <div className="relative grid min-h-screen place-items-center p-6">
      <div className="absolute right-6 top-6"><ThemeToggle /></div>
      <Card className="w-full max-w-md p-6">
        <form action={signIn} className="space-y-4">
          <div className="flex items-center gap-3">
            <div className="grid size-9 place-items-center rounded-md bg-primary text-primary-foreground"><KeyRound className="size-4" /></div>
            <div>
              <h1 className="text-lg font-semibold">Sign in to the deal room</h1>
              <p className="text-sm text-muted-foreground">Project Nordlicht</p>
            </div>
          </div>
          <p className="text-sm text-muted-foreground">
            Paste an access token. For the demo, create one with{" "}
            <code className="rounded bg-muted px-1">python -m api.auth anna seller_cfo</code>.
          </p>
          {message && (
            <p role="alert" className="rounded-md border border-danger/40 bg-danger-muted p-2 text-sm text-danger">
              {message}
            </p>
          )}
          <textarea name="token" required rows={4} aria-label="Access token"
            className="w-full rounded-md border bg-background p-2 font-mono text-xs focus:outline-none focus:ring-2 focus:ring-accent/50" />
          <Button className="w-full">Sign in</Button>
        </form>
      </Card>
    </div>
  );
}
