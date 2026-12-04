import { NextResponse } from "next/server";

export function rejectCrossOriginPost(request: Request): NextResponse | null {
  const origin = request.headers.get("origin");
  const configuredOrigins = process.env.APP_ORIGIN
    ? process.env.APP_ORIGIN.split(",").flatMap((value) => {
        try {
          return [new URL(value.trim()).origin];
        } catch {
          return [];
        }
      })
    : [new URL(request.url).origin];
  if (!origin || !configuredOrigins.includes(origin)) {
    return NextResponse.json(
      { error: { code: "origin_rejected", message: "Request origin could not be verified." } },
      { status: 403, headers: { "Cache-Control": "no-store" } },
    );
  }
  return null;
}
