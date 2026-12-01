import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import {
  ACCESS_COOKIE,
  accessCookieOptions,
  expiredCookieOptions,
  REFRESH_COOKIE,
  refreshCookieOptions,
} from "@/lib/auth/cookies";
import { djangoUrl, requestTokenRefresh } from "@/lib/auth/django";
import { rejectCrossOriginPost } from "@/lib/auth/origin";

export const runtime = "nodejs";

export async function POST(request: Request) {
  const originError = rejectCrossOriginPost(request);
  if (originError) return originError;

  const jar = await cookies();
  let access = jar.get(ACCESS_COOKIE)?.value;
  let refresh = jar.get(REFRESH_COOKIE)?.value;
  if (access && refresh) {
    let result = await blacklist(access, refresh);
    if (!result.ok) {
      const rotated = await requestTokenRefresh(refresh);
      if (rotated) {
        access = rotated.access;
        refresh = rotated.refresh;
        result = await blacklist(access, refresh);
      }
    }
  }

  const response = new NextResponse(null, { status: 204, headers: { "Cache-Control": "no-store" } });
  response.cookies.set(ACCESS_COOKIE, "", expiredCookieOptions());
  response.cookies.set(REFRESH_COOKIE, "", expiredCookieOptions());
  return response;
}

async function blacklist(access: string, refresh: string): Promise<{ ok: boolean }> {
  try {
    const response = await fetch(djangoUrl("auth/logout/"), {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${access}` },
      body: JSON.stringify({ refresh }),
      cache: "no-store",
    });
    return { ok: response.ok };
  } catch {
    return { ok: false };
  }
}
