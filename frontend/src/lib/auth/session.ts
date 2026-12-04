import { cookies } from "next/headers";

import { ACCESS_COOKIE, REFRESH_COOKIE } from "@/lib/auth/cookies";
import { djangoUrl, requestTokenRefresh } from "@/lib/auth/django";
import type { PublicUser } from "@/lib/auth/types";

export type SessionLookup =
  | { user: PublicUser; access: string; refresh: string; rotated: boolean; unavailable?: false }
  | { user: null; access: null; refresh: null; rotated: false; unavailable?: boolean };

export async function lookupSession(): Promise<SessionLookup> {
  const jar = await cookies();
  let access = jar.get(ACCESS_COOKIE)?.value ?? null;
  let refresh = jar.get(REFRESH_COOKIE)?.value ?? null;
  if (!access || !refresh) return { user: null, access: null, refresh: null, rotated: false };

  let response = await fetchProfile(access);
  let rotated = false;
  if (response.status >= 500) {
    return { user: null, access: null, refresh: null, rotated: false, unavailable: true };
  }
  if (response.status === 401) {
    const tokens = await requestTokenRefresh(refresh);
    if (!tokens) return { user: null, access: null, refresh: null, rotated: false };
    access = tokens.access;
    refresh = tokens.refresh;
    rotated = true;
    response = await fetchProfile(access);
  }
  if (response.status >= 500) {
    return { user: null, access: null, refresh: null, rotated: false, unavailable: true };
  }
  if (!response.ok) return { user: null, access: null, refresh: null, rotated: false };

  const user: unknown = await response.json();
  if (!isPublicUser(user)) return { user: null, access: null, refresh: null, rotated: false };
  return { user, access, refresh, rotated };
}

async function fetchProfile(access: string): Promise<Response> {
  try {
    return await fetch(djangoUrl("auth/profile/"), {
      headers: { Authorization: `Bearer ${access}` },
      cache: "no-store",
    });
  } catch {
    return new Response(null, { status: 503 });
  }
}

function isPublicUser(value: unknown): value is PublicUser {
  if (!value || typeof value !== "object") return false;
  const user = value as Record<string, unknown>;
  return typeof user.id === "number"
    && typeof user.username === "string"
    && typeof user.email === "string"
    && ["standard_user", "researcher", "administrator"].includes(String(user.role));
}
