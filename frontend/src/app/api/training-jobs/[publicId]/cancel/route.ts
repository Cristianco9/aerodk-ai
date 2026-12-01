import { NextResponse } from "next/server";

import { accessCookieOptions, ACCESS_COOKIE, REFRESH_COOKIE, refreshCookieOptions } from "@/lib/auth/cookies";
import { djangoUrl } from "@/lib/auth/django";
import { rejectCrossOriginPost } from "@/lib/auth/origin";
import { lookupSession } from "@/lib/auth/session";

export const runtime = "nodejs";

export async function POST(request: Request, context: { params: Promise<{ publicId: string }> }) {
  const originError = rejectCrossOriginPost(request);
  if (originError) return originError;
  const { publicId } = await context.params;
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(publicId)) {
    return errorResponse("not_found", "Training job was not found.", 404);
  }

  const session = await lookupSession();
  if (!session.user) return errorResponse(session.unavailable ? "service_unavailable" : "unauthenticated", "Your authenticated session is required.", session.unavailable ? 503 : 401);
  try {
    const upstream = await fetch(djangoUrl(`training-jobs/${publicId}/cancel/`), {
      method: "POST",
      headers: { Authorization: `Bearer ${session.access}`, "Content-Type": "application/json" },
      body: "{}", cache: "no-store",
    });
    return withSession(await upstream.json().catch(() => null), upstream.status, session.rotated ? session : null);
  } catch {
    return withSession({ error: { code: "service_unavailable", message: "The training service is temporarily unavailable." } }, 503, session.rotated ? session : null);
  }
}

function withSession(body: unknown, status: number, session: { access: string; refresh: string } | null) {
  const response = NextResponse.json(body ?? { error: { code: "invalid_response" } }, { status, headers: { "Cache-Control": "no-store" } });
  if (session) {
    response.cookies.set(ACCESS_COOKIE, session.access, accessCookieOptions());
    response.cookies.set(REFRESH_COOKIE, session.refresh, refreshCookieOptions());
  }
  return response;
}
function errorResponse(code: string, message: string, status: number) { return NextResponse.json({ error: { code, message } }, { status, headers: { "Cache-Control": "no-store" } }); }
