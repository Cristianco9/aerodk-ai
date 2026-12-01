import { NextResponse } from "next/server";

export function rejectCrossOriginPost(request: Request): NextResponse | null {
  const origin = request.headers.get("origin");
  const expectedOrigin = process.env.APP_ORIGIN
    ? new URL(process.env.APP_ORIGIN).origin
    : new URL(request.url).origin;
  if (!origin || origin !== expectedOrigin) {
    return NextResponse.json(
      { error: { code: "origin_rejected", message: "Request origin could not be verified." } },
      { status: 403, headers: { "Cache-Control": "no-store" } },
    );
  }
  return null;
}
