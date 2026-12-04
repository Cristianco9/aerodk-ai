export type PublicUser = {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  role: "standard_user" | "researcher" | "administrator";
};

export type AuthError = {
  error?: { message?: string; details?: unknown };
  detail?: string;
};
