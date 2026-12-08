import { TOKEN_MESSAGES } from "@/lib/token";
import { signIn } from "../actions";

type Props = { searchParams: Promise<{ error?: string }> };

export default async function LoginPage({ searchParams }: Props) {
  const { error } = await searchParams;
  const message = error ? TOKEN_MESSAGES[error as keyof typeof TOKEN_MESSAGES] : undefined;
  return (
    <form action={signIn} className="mx-auto mt-24 max-w-md space-y-4 rounded-lg bg-white p-6 shadow">
      <h1 className="text-xl font-semibold">Sign in to the deal room</h1>
      <p className="text-sm text-slate-600">
        Paste an access token. For the demo, create one with{" "}
        <code className="rounded bg-slate-100 px-1">python -m api.auth anna seller_cfo</code>.
      </p>
      {message && (
        <p role="alert" className="rounded border border-red-300 bg-red-50 p-2 text-sm text-red-800">
          {message}
        </p>
      )}
      <textarea name="token" required rows={4}
        className="w-full rounded border border-slate-300 p-2 font-mono text-xs" />
      <button className="rounded bg-slate-900 px-4 py-2 text-white">Sign in</button>
    </form>
  );
}
