import { signIn } from "../actions";

export default function LoginPage() {
  return (
    <form action={signIn} className="mx-auto mt-24 max-w-md space-y-4 rounded-lg bg-white p-6 shadow">
      <h1 className="text-xl font-semibold">Sign in to the deal room</h1>
      <p className="text-sm text-slate-600">
        Paste an access token. For the demo, create one with{" "}
        <code className="rounded bg-slate-100 px-1">python -m api.auth anna seller_cfo</code>.
      </p>
      <textarea name="token" required rows={4}
        className="w-full rounded border border-slate-300 p-2 font-mono text-xs" />
      <button className="rounded bg-slate-900 px-4 py-2 text-white">Sign in</button>
    </form>
  );
}
