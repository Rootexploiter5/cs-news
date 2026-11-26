"use client";

import React, { useEffect } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";

export default function ErrorBoundary({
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
        context: "AppErrorBoundary",
        message: error.message || "Unhandled React error",
        digest: error.digest,
      }),
    }).catch(() => {});
  }, [error]);

  return (
    <div className="flex h-screen w-screen flex-col items-center justify-center bg-slate-950 p-6 text-center text-slate-200">
      <div className="max-w-md rounded-2xl border border-red-500/30 bg-slate-900 p-6 shadow-xl space-y-4">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-950/60 border border-red-500/40 text-red-400">
          <AlertTriangle className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-bold text-white">Sentinel AI encountered an error</h2>
        <p className="text-xs text-slate-400">
          This incident has been logged automatically for diagnostics. You can retry loading the workspace below.
        </p>
        <button
          onClick={reset}
          className="inline-flex items-center gap-2 rounded-lg bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500 transition"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          <span>Reload Workspace</span>
        </button>
      </div>
    </div>
  );
}
