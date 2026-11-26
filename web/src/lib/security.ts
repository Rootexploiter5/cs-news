import crypto from "crypto";
import { NextRequest, NextResponse } from "next/server";

export const AUTH_COOKIE_NAME = "sentinel_session";

interface RateBucket {
  count: number;
  resetAt: number;
}

const rateBuckets = new Map<string, RateBucket>();

function getConfiguredAccessKey(): string {
  return (process.env.SENTINEL_ACCESS_KEY || "").trim();
}

export function isAuthRequired(): boolean {
  return getConfiguredAccessKey().length > 0;
}

function deriveCookieSignature(secret: string): string {
  return crypto.createHmac("sha256", secret).update("sentinel-ai-session-v1").digest("hex");
}

function timingSafeEqualStr(a: string, b: string): boolean {
  const hashA = crypto.createHash("sha256").update(a).digest();
  const hashB = crypto.createHash("sha256").update(b).digest();
  return crypto.timingSafeEqual(hashA, hashB);
}

export function verifyAccessKey(candidate: string): boolean {
  const secret = getConfiguredAccessKey();
  if (!secret) return true;
  if (!candidate) return false;
  return timingSafeEqualStr(candidate.trim(), secret);
}

export function createSessionToken(): string {
  const secret = getConfiguredAccessKey();
  if (!secret) return "";
  return deriveCookieSignature(secret);
}

export function isRequestAuthenticated(request: NextRequest): boolean {
  const secret = getConfiguredAccessKey();
  if (!secret) return true;

  const authHeader = request.headers.get("authorization") || "";
  if (authHeader.toLowerCase().startsWith("bearer ")) {
    const token = authHeader.slice(7).trim();
    if (timingSafeEqualStr(token, secret)) {
      return true;
    }
  }

  const cookieVal = request.cookies.get(AUTH_COOKIE_NAME)?.value || "";
  if (cookieVal && timingSafeEqualStr(cookieVal, deriveCookieSignature(secret))) {
    return true;
  }

  return false;
}

export function requireApiAccess(request: NextRequest): NextResponse | null {
  if (!isRequestAuthenticated(request)) {
    return NextResponse.json(
      { success: false, error: "Unauthorized. Valid access key required." },
      { status: 401 }
    );
  }
  return null;
}

export function getClientIp(request: NextRequest): string {
  const forwarded = request.headers.get("x-forwarded-for");
  if (forwarded) {
    return forwarded.split(",")[0].trim();
  }
  return request.headers.get("x-real-ip") || "127.0.0.1";
}

/**
 * Simple in-memory fixed-window rate limiter per IP + route key.
 */
export function checkRateLimit(
  request: NextRequest,
  routeKey: string,
  limit: number,
  windowMs: number
): NextResponse | null {
  const now = Date.now();
  const ip = getClientIp(request);
  const bucketKey = `${routeKey}:${ip}`;
  const existing = rateBuckets.get(bucketKey);

  if (!existing || now >= existing.resetAt) {
    rateBuckets.set(bucketKey, { count: 1, resetAt: now + windowMs });
    return null;
  }

  if (existing.count >= limit) {
    const retryAfterSec = Math.max(1, Math.ceil((existing.resetAt - now) / 1000));
    return NextResponse.json(
      { success: false, error: "Rate limit exceeded. Please wait before retrying." },
      {
        status: 429,
        headers: { "Retry-After": String(retryAfterSec) },
      }
    );
  }

  existing.count += 1;
  return null;
}
