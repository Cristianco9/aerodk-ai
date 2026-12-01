import { NextResponse } from "next/server";

export function rejectCrossOriginPost(request: Request): NextResponse | null {
  const origin = request.headers.get("origin");
  if (!origin || origin !== new URL(request.url).origin) {
    return NextResponse.json(
      { error: { code: "origin_rejected", message: "Request origin could not be verified." } },
      { status: 403, headers: { "Cache-Control": "no-store" } },
    );
  }
  return null;
}
