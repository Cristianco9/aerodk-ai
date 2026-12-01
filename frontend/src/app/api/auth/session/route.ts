import { NextResponse } from "next/server";

import {
  ACCESS_COOKIE,
  accessCookieOptions,
  expiredCookieOptions,
  REFRESH_COOKIE,
  refreshCookieOptions,
} from "@/lib/auth/cookies";
import { lookupSession } from "@/lib/auth/session";

export const runtime = "nodejs";

export async function GET() {
  const session = await lookupSession();
  if (session.unavailable) {
    return NextResponse.json(
      { error: { code: "service_unavailable", message: "The account service is temporarily unavailable." } },
      { status: 503, headers: { "Cache-Control": "no-store" } },
    );
  }
  if (!session.user || !session.access || !session.refresh) {
    const response = NextResponse.json(
      { error: { code: "unauthenticated", message: "Your session has expired. Sign in again." } },
      { status: 401, headers: { "Cache-Control": "no-store" } },
    );
    response.cookies.set(ACCESS_COOKIE, "", expiredCookieOptions());
    response.cookies.set(REFRESH_COOKIE, "", expiredCookieOptions());
    return response;
  }

  const response = NextResponse.json(session.user, { headers: { "Cache-Control": "no-store" } });
  if (session.rotated) {
    response.cookies.set(ACCESS_COOKIE, session.access, accessCookieOptions());
    response.cookies.set(REFRESH_COOKIE, session.refresh, refreshCookieOptions());
  }
  return response;
}
