import { NextRequest, NextResponse } from "next/server";
import { reportServerError } from "@/lib/errorTracker";
import { checkRateLimit } from "@/lib/security";

export const dynamic = "force-dynamic";

export async function POST(request: NextRequest) {
  const limited = checkRateLimit(request, "errors", 10, 60_000);
  if (limited) return limited;

  try {
    const body = await request.json();
    const context = typeof body?.context === "string" ? body.context.slice(0, 120) : "ClientBoundary";
    const message = typeof body?.message === "string" ? body.message.slice(0, 1000) : "Unknown client error";
    const digest = typeof body?.digest === "string" ? body.digest.slice(0, 80) : undefined;

    await reportServerError(`Client:${context}`, new Error(message), { digest });
    return NextResponse.json({ success: true });
  } catch {
    return NextResponse.json({ success: false }, { status: 400 });
  }
}
