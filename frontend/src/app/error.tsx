"use client";

import { useEffect } from "react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 text-slate-200">
      <h1 className="text-2xl font-semibold">Something went wrong</h1>
      <p className="text-slate-400">{error.message}</p>
      <button
        onClick={reset}
        className="rounded-lg bg-teal-400 px-4 py-2 font-medium text-slate-950"
      >
        Try again
      </button>
    </div>
  );
}
