"use client";
// Shown when a page or the shell throws, for example when the API is down.
// reset() renders the page again, which retries the request.
import { TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function Error({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="mx-auto mt-32 flex max-w-md flex-col items-center gap-3 text-center">
      <TriangleAlert className="size-8 text-danger" />
      <h2 className="text-lg font-semibold">Could not load the deal room</h2>
      <p className="text-sm text-muted-foreground">
        The API did not answer. Check that it is running (uvicorn api.main:app) and try again.
      </p>
      <Button variant="outline" onClick={reset}>Try again</Button>
    </div>
  );
}
