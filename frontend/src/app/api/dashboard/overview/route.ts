import { NextResponse } from "next/server";

import { accessCookieOptions, ACCESS_COOKIE, REFRESH_COOKIE, refreshCookieOptions } from "@/lib/auth/cookies";
import { djangoUrl } from "@/lib/auth/django";
import { lookupSession } from "@/lib/auth/session";

export const runtime = "nodejs";

const ENDPOINTS = {
  satellites: "satellites/?page_size=1",
  orbitalObservations: "orbital-data/?page_size=1",
  spaceWeather: "space-weather/?page_size=1",
  datasets: "datasets/?page_size=1",
  models: "models/",
  predictions: "predictions/",
  trainingJobs: "training-jobs/",
} as const;

type OverviewActivity = { id: string; type: "prediction" | "training"; title: string; detail: string; status: string; created_at: string };

export async function GET() {
  const session = await lookupSession();
  if (!session.user) {
    return NextResponse.json({ error: { code: session.unavailable ? "service_unavailable" : "unauthenticated" } }, {
      status: session.unavailable ? 503 : 401,
      headers: { "Cache-Control": "no-store" },
    });
  }

  const entries = Object.entries(ENDPOINTS) as [keyof typeof ENDPOINTS, string][];
  const responses = await Promise.all(entries.map(async ([key, path]) => {
    try {
      const response = await fetch(djangoUrl(path), {
        headers: { Authorization: `Bearer ${session.access}` },
        cache: "no-store",
      });
      return { key, status: response.status, body: await response.json().catch(() => null) };
    } catch {
      return { key, status: 503, body: null };
    }
  }));

  if (responses.some((item) => item.status === 401)) {
    return withSession({ error: { code: "unauthenticated" } }, 401, session.rotated ? session : null);
  }
  const unavailable = responses.filter((item) => item.status >= 400).map((item) => item.key);
  const byKey = new Map(responses.map((item) => [item.key, item]));
  const counts = Object.fromEntries(entries.map(([key]) => {
    const result = byKey.get(key);
    return [key, result && result.status < 400 ? countOf(result.body) : null];
  })) as Record<keyof typeof ENDPOINTS, number | null>;
  const activities = [
    ...asArray(byKey.get("predictions")?.body).map(predictionActivity),
    ...asArray(byKey.get("trainingJobs")?.body).map(trainingActivity),
  ].filter((activity): activity is OverviewActivity => activity !== null)
    .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))
    .slice(0, 6);

  return withSession({ counts, unavailable, activities }, 200, session.rotated ? session : null);
}

function countOf(value: unknown): number | null {
  if (Array.isArray(value)) return value.length;
  if (value && typeof value === "object" && "count" in value && typeof value.count === "number") return value.count;
  return null;
}

function asArray(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value) ? value.filter((item): item is Record<string, unknown> => Boolean(item) && typeof item === "object") : [];
}

function predictionActivity(value: Record<string, unknown>): OverviewActivity | null {
  if (typeof value.public_id !== "string" || typeof value.created_at !== "string" || typeof value.estimate !== "number") return null;
  const horizon = typeof value.horizon_hours === "number" ? `${value.horizon_hours}h horizon` : "saved estimate";
  const estimate = `${value.estimate > 0 ? "+" : ""}${value.estimate.toFixed(4)} km`;
  return {
    id: `prediction-${value.public_id}`,
    type: "prediction",
    title: `Orbital change estimate · ${estimate}`,
    detail: `Model inference · ${horizon}`,
    status: "ESTIMATE",
    created_at: value.created_at,
  };
}

function trainingActivity(value: Record<string, unknown>): OverviewActivity | null {
  if (typeof value.public_id !== "string" || typeof value.created_at !== "string" || typeof value.status !== "string") return null;
  const name = typeof value.name === "string" ? value.name : "Training run";
  const featureSet = value.feature_set === "orbital_only" ? "Orbital features" : "Orbital + space weather";
  return {
    id: `training-${value.public_id}`,
    type: "training",
    title: name,
    detail: `Model training · ${featureSet}`,
    status: value.status,
    created_at: value.created_at,
  };
}

function withSession(body: unknown, status: number, session: { access: string; refresh: string } | null) {
  const response = NextResponse.json(body, { status, headers: { "Cache-Control": "no-store" } });
  if (session) {
    response.cookies.set(ACCESS_COOKIE, session.access, accessCookieOptions());
    response.cookies.set(REFRESH_COOKIE, session.refresh, refreshCookieOptions());
  }
  return response;
}
