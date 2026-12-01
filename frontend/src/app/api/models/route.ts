import { NextResponse } from "next/server";

import { accessCookieOptions, ACCESS_COOKIE, REFRESH_COOKIE, refreshCookieOptions } from "@/lib/auth/cookies";
import { djangoUrl } from "@/lib/auth/django";
import { lookupSession } from "@/lib/auth/session";

export const runtime = "nodejs";

export async function GET() {
  const session = await lookupSession();
  if (!session.user) return NextResponse.json({ error: { code: session.unavailable ? "service_unavailable" : "unauthenticated" } }, {
    status: session.unavailable ? 503 : 401, headers: { "Cache-Control": "no-store" },
  });
  try {
    const upstream = await fetch(djangoUrl("models/"), {
      headers: { Authorization: `Bearer ${session.access}` }, cache: "no-store",
    });
    const response = NextResponse.json(await upstream.json().catch(() => null), {
      status: upstream.status, headers: { "Cache-Control": "no-store" },
    });
    if (session.rotated) {
      response.cookies.set(ACCESS_COOKIE, session.access, accessCookieOptions());
      response.cookies.set(REFRESH_COOKIE, session.refresh, refreshCookieOptions());
    }
    return response;
  } catch {
    const response = NextResponse.json({ error: { code: "service_unavailable" } }, { status: 503, headers: { "Cache-Control": "no-store" } });
    if (session.rotated) {
      response.cookies.set(ACCESS_COOKIE, session.access, accessCookieOptions());
      response.cookies.set(REFRESH_COOKIE, session.refresh, refreshCookieOptions());
    }
    return response;
  }
}
