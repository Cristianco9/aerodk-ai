import { NextResponse } from "next/server";

import { djangoUrl } from "@/lib/auth/django";
import { rejectCrossOriginPost } from "@/lib/auth/origin";

export const runtime = "nodejs";

export async function POST(request: Request) {
  const originError = rejectCrossOriginPost(request);
  if (originError) return originError;

  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return errorResponse("invalid_request", "Review the form fields and try again.", 400);
  }
  if (!payload || typeof payload !== "object") {
    return errorResponse("invalid_request", "Review the form fields and try again.", 400);
  }
  const body = payload as Record<string, unknown>;
  const required = ["username", "email", "password", "password_confirm"];
  if (required.some((key) => typeof body[key] !== "string" || !body[key])) {
    return errorResponse("invalid_request", "Complete the required fields.", 400);
  }
  if (body.password !== body.password_confirm) {
    return errorResponse("password_mismatch", "The passwords do not match.", 400);
  }

  const registration = {
    username: body.username,
    email: body.email,
    first_name: typeof body.first_name === "string" ? body.first_name : "",
    last_name: typeof body.last_name === "string" ? body.last_name : "",
    password: body.password,
    password_confirm: body.password_confirm,
  };

  try {
    const upstream = await fetch(djangoUrl("auth/register/"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(registration),
      cache: "no-store",
    });
    const result: unknown = await upstream.json().catch(() => null);
    if (!upstream.ok) {
      const message = validationMessage(result) ?? "Account could not be created. Review the fields and try again.";
      return errorResponse("registration_failed", message, upstream.status === 429 ? 429 : upstream.status);
    }
    return NextResponse.json({ ok: true }, { status: 201, headers: { "Cache-Control": "no-store" } });
  } catch {
    return errorResponse("service_unavailable", "The registration service is temporarily unavailable.", 503);
  }
}

function validationMessage(value: unknown): string | null {
  if (!value || typeof value !== "object") return null;
  const record = value as Record<string, unknown>;
  if (typeof record.error === "object" && record.error && "message" in record.error) {
    const message = (record.error as Record<string, unknown>).message;
    if (typeof message === "string") return message;
  }
  if (typeof record.detail === "string") return record.detail;
  const details = record.error && typeof record.error === "object" ? (record.error as Record<string, unknown>).details : record;
  if (!details || typeof details !== "object") return null;
  for (const value of Object.values(details)) {
    if (typeof value === "string") return value;
    if (Array.isArray(value) && typeof value[0] === "string") return value[0];
  }
  return null;
}

function errorResponse(code: string, message: string, status: number) {
  return NextResponse.json({ error: { code, message } }, { status, headers: { "Cache-Control": "no-store" } });
}
