export const ACCESS_COOKIE = "aerodk_access";
export const REFRESH_COOKIE = "aerodk_refresh";

type CookieOptions = {
  httpOnly: boolean;
  secure: boolean;
  sameSite: "lax";
  path: string;
  maxAge?: number;
  expires?: Date;
};

const baseOptions: CookieOptions = {
  httpOnly: true,
  secure: process.env.AUTH_COOKIE_SECURE
    ? process.env.AUTH_COOKIE_SECURE === "true"
    : process.env.NODE_ENV === "production",
  sameSite: "lax",
  path: "/",
};

export function accessCookieOptions(): CookieOptions {
  return { ...baseOptions, maxAge: 10 * 60 };
}

export function refreshCookieOptions(): CookieOptions {
  return { ...baseOptions, maxAge: 24 * 60 * 60 };
}

export function expiredCookieOptions(): CookieOptions {
  return { ...baseOptions, maxAge: 0, expires: new Date(0) };
}
