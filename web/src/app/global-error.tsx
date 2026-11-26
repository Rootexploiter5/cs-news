"use client";

import React, { useEffect } from "react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    fetch("/api/errors", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        context: "RootLayoutErrorBoundary",
        message: error.message || "Unhandled global layout error",
        digest: error.digest,
      }),
    }).catch(() => {});
  }, [error]);

  return (
    <html lang="en" className="dark">
      <body className="flex h-screen w-screen items-center justify-center bg-slate-950 p-6 text-slate-100">
        <div className="max-w-md rounded-2xl border border-red-500/30 bg-slate-900 p-6 text-center space-y-4">
          <h2 className="text-lg font-bold">Critical UI Error</h2>
          <p className="text-xs text-slate-400">
            The incident was reported to the error tracker.
          </p>
          <button
            onClick={reset}
            className="rounded-lg bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
          >
            Try Again
          </button>
        </div>
      </body>
    </html>
  );
}
