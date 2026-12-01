import { NextResponse } from "next/server";

import { accessCookieOptions, ACCESS_COOKIE, REFRESH_COOKIE, refreshCookieOptions } from "@/lib/auth/cookies";
import { djangoUrl } from "@/lib/auth/django";
import { rejectCrossOriginPost } from "@/lib/auth/origin";
import { lookupSession } from "@/lib/auth/session";

export const runtime = "nodejs";

const MAX_CSV_BYTES = 5 * 1024 * 1024;
const ALLOWED_LIST_PARAMS = new Set(["page", "page_size"]);

export async function GET(request: Request) {
  const session = await lookupSession();
  if (!session.user) {
    return NextResponse.json({ error: { code: session.unavailable ? "service_unavailable" : "unauthenticated" } }, {
      status: session.unavailable ? 503 : 401,
      headers: { "Cache-Control": "no-store" },
    });
  }

  const query = new URLSearchParams();
  for (const [key, value] of new URL(request.url).searchParams) {
    if (ALLOWED_LIST_PARAMS.has(key)) query.set(key, value);
  }
  try {
    const upstream = await fetch(`${djangoUrl("datasets/")}${query.size ? `?${query}` : ""}`, {
      headers: { Authorization: `Bearer ${session.access}` },
      cache: "no-store",
    });
    return responseWithSession(await upstream.json().catch(() => null), upstream.status, session.rotated ? session : null);
  } catch {
    return responseWithSession({ error: { code: "service_unavailable" } }, 503, session.rotated ? session : null);
  }
}

export async function POST(request: Request) {
  const originError = rejectCrossOriginPost(request);
  if (originError) return originError;

  const contentType = request.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase().startsWith("multipart/form-data")) {
    return errorResponse("invalid_request", "Submit the dataset as a multipart CSV upload.", 400);
  }
  const contentLength = Number(request.headers.get("content-length") ?? 0);
  if (contentLength > MAX_CSV_BYTES + 64 * 1024) {
    return errorResponse("file_too_large", "CSV files must be 5 MiB or smaller.", 413);
  }

  const session = await lookupSession();
  if (!session.user) {
    return NextResponse.json({ error: { code: session.unavailable ? "service_unavailable" : "unauthenticated" } }, {
      status: session.unavailable ? 503 : 401,
      headers: { "Cache-Control": "no-store" },
    });
  }

  let incoming: FormData;
  try {
    incoming = await request.formData();
  } catch {
    return responseWithSession({ error: { code: "invalid_request", message: "The upload form could not be read." } }, 400, session.rotated ? session : null);
  }

  const name = field(incoming, "name").trim();
  const file = incoming.get("csv_file");
  if (!name || name.length > 120 || !(file instanceof File)) {
    return responseWithSession({ error: { code: "invalid_request", message: "Provide a dataset name and CSV file." } }, 400, session.rotated ? session : null);
  }
  if (file.size < 1 || file.size > MAX_CSV_BYTES) {
    return responseWithSession({ error: { code: "file_too_large", message: "CSV files must be between 1 byte and 5 MiB." } }, 400, session.rotated ? session : null);
  }
  if (!file.name.toLowerCase().endsWith(".csv")) {
    return responseWithSession({ error: { code: "invalid_file_type", message: "Only CSV files are accepted." } }, 400, session.rotated ? session : null);
  }

  const payload = new FormData();
  payload.set("name", name);
  payload.set("description", field(incoming, "description").slice(0, 10_000));
  payload.set("source", field(incoming, "source").slice(0, 64));
  payload.set("source_reference", field(incoming, "source_reference").slice(0, 500));
  payload.set("csv_file", file, file.name);

  try {
    const upstream = await fetch(djangoUrl("datasets/"), {
      method: "POST",
      headers: { Authorization: `Bearer ${session.access}` },
      body: payload,
      cache: "no-store",
    });
    return responseWithSession(await upstream.json().catch(() => null), upstream.status, session.rotated ? session : null);
  } catch {
    return responseWithSession({ error: { code: "service_unavailable", message: "Dataset validation is temporarily unavailable." } }, 503, session.rotated ? session : null);
  }
}

function field(form: FormData, name: string): string {
  const value = form.get(name);
  return typeof value === "string" ? value : "";
}

function responseWithSession(body: unknown, status: number, session: { access: string; refresh: string } | null) {
  const response = NextResponse.json(body ?? { error: { code: "invalid_response" } }, {
    status,
    headers: { "Cache-Control": "no-store" },
  });
  if (session) {
    response.cookies.set(ACCESS_COOKIE, session.access, accessCookieOptions());
    response.cookies.set(REFRESH_COOKIE, session.refresh, refreshCookieOptions());
  }
  return response;
}

function errorResponse(code: string, message: string, status: number) {
  return NextResponse.json({ error: { code, message } }, { status, headers: { "Cache-Control": "no-store" } });
}
