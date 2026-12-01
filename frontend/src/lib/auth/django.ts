const apiBase = (process.env.DJANGO_API_URL ?? "http://127.0.0.1:8000/api/v1").replace(/\/$/, "");

export function djangoUrl(path: string): string {
  return `${apiBase}/${path.replace(/^\//, "")}`;
}

export async function requestTokenRefresh(refresh: string): Promise<{ access: string; refresh: string } | null> {
  try {
    const response = await fetch(djangoUrl("auth/token/refresh/"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
      cache: "no-store",
    });
    if (!response.ok) return null;
    const tokens: unknown = await response.json();
    if (!isTokenPair(tokens)) return null;
    return tokens;
  } catch {
    return null;
  }
}

export function isTokenPair(value: unknown): value is { access: string; refresh: string } {
  if (!value || typeof value !== "object") return false;
  const tokens = value as Record<string, unknown>;
  return typeof tokens.access === "string" && typeof tokens.refresh === "string";
}
