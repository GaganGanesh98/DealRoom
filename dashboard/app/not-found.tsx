import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto mt-32 max-w-md space-y-2 text-center">
      <h1 className="text-lg font-semibold">Page not found</h1>
      <p className="text-sm text-muted-foreground">It does not exist, or your role cannot see it.</p>
      <Link href="/" className="text-sm text-accent hover:underline">Back to the overview</Link>
    </div>
  );
}
