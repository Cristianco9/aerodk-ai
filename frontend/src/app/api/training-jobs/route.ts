import { NextResponse } from "next/server";

import { accessCookieOptions, ACCESS_COOKIE, REFRESH_COOKIE, refreshCookieOptions } from "@/lib/auth/cookies";
import { djangoUrl } from "@/lib/auth/django";
import { rejectCrossOriginPost } from "@/lib/auth/origin";
import { lookupSession } from "@/lib/auth/session";

export const runtime = "nodejs";

const CREATE_FIELDS = ["dataset", "name", "feature_set", "seed", "epochs", "batch_size", "patience", "learning_rate"] as const;

export async function GET() {
  const session = await lookupSession();
  if (!session.user) return authError(session.unavailable ? 503 : 401, session.unavailable ? "service_unavailable" : "unauthenticated");
  try {
    const upstream = await fetch(djangoUrl("training-jobs/"), {
      headers: { Authorization: `Bearer ${session.access}` }, cache: "no-store",
    });
    return withSession(await upstream.json().catch(() => null), upstream.status, session.rotated ? session : null);
  } catch {
    return withSession({ error: { code: "service_unavailable" } }, 503, session.rotated ? session : null);
  }
}

export async function POST(request: Request) {
  const originError = rejectCrossOriginPost(request);
  if (originError) return originError;
  let incoming: unknown;
  try { incoming = await request.json(); } catch { return errorResponse("invalid_request", "Review the training settings and try again.", 400); }
  if (!incoming || typeof incoming !== "object" || Array.isArray(incoming)) {
    return errorResponse("invalid_request", "Review the training settings and try again.", 400);
  }
  const input = incoming as Record<string, unknown>;
  const payload: Record<string, unknown> = {};
  for (const key of CREATE_FIELDS) if (key in input) payload[key] = input[key];

  const session = await lookupSession();
  if (!session.user) return authError(session.unavailable ? 503 : 401, session.unavailable ? "service_unavailable" : "unauthenticated");
  try {
    const upstream = await fetch(djangoUrl("training-jobs/"), {
      method: "POST",
      headers: { Authorization: `Bearer ${session.access}`, "Content-Type": "application/json" },
      body: JSON.stringify(payload), cache: "no-store",
    });
    return withSession(await upstream.json().catch(() => null), upstream.status, session.rotated ? session : null);
  } catch {
    return withSession({ error: { code: "service_unavailable", message: "The training queue is temporarily unavailable." } }, 503, session.rotated ? session : null);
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
function authError(status: number, code: string) { return errorResponse(code, "Your authenticated session is required.", status); }
function errorResponse(code: string, message: string, status: number) { return NextResponse.json({ error: { code, message } }, { status, headers: { "Cache-Control": "no-store" } }); }
