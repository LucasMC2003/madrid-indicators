"use client";
/** Route error boundary: a render failure shows a Spanish message with retry and the table, never a blank page. */
import Link from "next/link";
import { useEffect } from "react";
import commonCopy from "@/copy/es/common.json";

const states = commonCopy.states;

export default function RouteError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error("Route failed", error);
  }, [error]);
  return (
    <div role="alert" className="mx-auto max-w-prose space-y-4 px-4 py-12">
      <h1 className="text-2xl font-semibold">{states.error}</h1>
      <p className="flex flex-wrap items-center gap-4">
        <button
          type="button"
          onClick={reset}
          className="inline-flex min-h-10 items-center rounded-md border border-input bg-card px-3 font-medium hover:bg-muted"
        >
          {states.retry}
        </button>
        <Link href="/datos/" className="text-primary underline underline-offset-2">
          {states.seeTable}
        </Link>
      </p>
    </div>
  );
}
