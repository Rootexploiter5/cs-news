import { NextRequest, NextResponse } from "next/server";
import {
  AUTH_COOKIE_NAME,
  checkRateLimit,
  createSessionToken,
  isAuthRequired,
  isRequestAuthenticated,
  verifyAccessKey,
} from "@/lib/security";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  return NextResponse.json({
    authRequired: isAuthRequired(),
    authenticated: isRequestAuthenticated(request),
  });
}

export async function POST(request: NextRequest) {
  const limited = checkRateLimit(request, "auth", 10, 60_000);
  if (limited) return limited;

  try {
    const body = await request.json();
    const accessKey = typeof body?.accessKey === "string" ? body.accessKey : "";

    if (!verifyAccessKey(accessKey)) {
      return NextResponse.json(
        { success: false, error: "Invalid access key." },
        { status: 401 }
      );
    }

    const res = NextResponse.json({ success: true, authenticated: true });
    if (isAuthRequired()) {
      res.cookies.set(AUTH_COOKIE_NAME, createSessionToken(), {
        httpOnly: true,
        sameSite: "lax",
        path: "/",
        maxAge: 60 * 60 * 24 * 7,
      });
    }
    return res;
  } catch {
    return NextResponse.json(
      { success: false, error: "Invalid request payload." },
      { status: 400 }
    );
  }
}

export async function DELETE() {
  const res = NextResponse.json({ success: true, authenticated: false });
  res.cookies.delete(AUTH_COOKIE_NAME);
  return res;
}
