import { KeyRound } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { demoEnabled } from "@/lib/api";
import { DEMO_ROLES, roleLabel } from "@/lib/nav";
import { TOKEN_MESSAGES } from "@/lib/token";
import { signIn, switchRole } from "../actions";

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
        {demoEnabled() && (
          <div className="mt-6 space-y-3 border-t pt-5">
            <p className="text-sm font-medium">Or try the demo as</p>
            <div className="grid grid-cols-2 gap-2">
              {DEMO_ROLES.map((role) => (
                // bind() fixes the role argument, so each form calls switchRole(role)
                <form key={role} action={switchRole.bind(null, role)}>
                  <Button variant="outline" className="w-full">{roleLabel(role)}</Button>
                </form>
              ))}
            </div>
            <p className="text-xs text-muted-foreground">Synthetic data. Demo sign-ins last one hour.</p>
          </div>
        )}
      </Card>
    </div>
  );
}
