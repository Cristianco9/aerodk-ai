import { NextResponse } from "next/server";

import { accessCookieOptions, ACCESS_COOKIE, REFRESH_COOKIE, refreshCookieOptions } from "@/lib/auth/cookies";
import { djangoUrl } from "@/lib/auth/django";
import { lookupSession } from "@/lib/auth/session";

export const runtime = "nodejs";

const allowedParams = new Set(["search", "object_type", "is_active", "ordering", "page", "page_size"]);

export async function GET(request: Request) {
  const session = await lookupSession();
  if (!session.user) {
    return NextResponse.json({ error: { code: session.unavailable ? "service_unavailable" : "unauthenticated" } }, {
      status: session.unavailable ? 503 : 401,
      headers: { "Cache-Control": "no-store" },
    });
  }

  const incoming = new URL(request.url).searchParams;
  const query = new URLSearchParams();
  for (const [key, value] of incoming) {
    if (allowedParams.has(key)) query.set(key, value);
  }

  try {
    const upstream = await fetch(`${djangoUrl("satellites/")}${query.size ? `?${query}` : ""}`, {
      headers: { Authorization: `Bearer ${session.access}` },
      cache: "no-store",
    });
    const body = await upstream.json().catch(() => null);
    const response = NextResponse.json(body ?? { error: { code: "invalid_response" } }, {
      status: upstream.status,
      headers: { "Cache-Control": "no-store" },
    });
    if (session.rotated) {
      response.cookies.set(ACCESS_COOKIE, session.access, accessCookieOptions());
      response.cookies.set(REFRESH_COOKIE, session.refresh, refreshCookieOptions());
    }
    return response;
  } catch {
    const response = NextResponse.json({ error: { code: "service_unavailable" } }, {
      status: 503,
      headers: { "Cache-Control": "no-store" },
    });
    if (session.rotated) {
      response.cookies.set(ACCESS_COOKIE, session.access, accessCookieOptions());
      response.cookies.set(REFRESH_COOKIE, session.refresh, refreshCookieOptions());
    }
    return response;
  }
}
