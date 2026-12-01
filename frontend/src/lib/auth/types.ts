export type PublicUser = {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
};

export type AuthError = {
  error?: { message?: string; details?: unknown };
  detail?: string;
};
