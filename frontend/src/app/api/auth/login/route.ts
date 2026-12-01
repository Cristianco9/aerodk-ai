import { NextResponse } from "next/server";

import { accessCookieOptions, REFRESH_COOKIE, refreshCookieOptions, ACCESS_COOKIE } from "@/lib/auth/cookies";
import { djangoUrl, isTokenPair } from "@/lib/auth/django";
import { rejectCrossOriginPost } from "@/lib/auth/origin";

export const runtime = "nodejs";

export async function POST(request: Request) {
  const originError = rejectCrossOriginPost(request);
  if (originError) return originError;

  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return errorResponse("invalid_request", "Enter a username and password.", 400);
  }
  if (!payload || typeof payload !== "object") {
    return errorResponse("invalid_request", "Enter a username and password.", 400);
  }
  const { username, password } = payload as Record<string, unknown>;
  if (typeof username !== "string" || !username.trim() || typeof password !== "string" || !password) {
    return errorResponse("invalid_request", "Enter a username and password.", 400);
  }

  try {
    const upstream = await fetch(djangoUrl("auth/token/"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: username.trim(), password }),
      cache: "no-store",
    });
    if (!upstream.ok) {
      if (upstream.status === 429) {
        return errorResponse("rate_limited", "Too many sign-in attempts. Wait a moment and try again.", 429);
      }
      return errorResponse("invalid_credentials", "Username or password is incorrect.", 401);
    }
    const tokens: unknown = await upstream.json();
    if (!isTokenPair(tokens)) return errorResponse("login_failed", "Sign in could not be completed.", 502);

    const response = NextResponse.json({ ok: true }, { headers: { "Cache-Control": "no-store" } });
    response.cookies.set(ACCESS_COOKIE, tokens.access, accessCookieOptions());
    response.cookies.set(REFRESH_COOKIE, tokens.refresh, refreshCookieOptions());
    return response;
  } catch {
    return errorResponse("service_unavailable", "The sign-in service is temporarily unavailable.", 503);
  }
}

function errorResponse(code: string, message: string, status: number) {
  return NextResponse.json({ error: { code, message } }, { status, headers: { "Cache-Control": "no-store" } });
}
