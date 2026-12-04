import { expect, test } from "@playwright/test";

test("sends anonymous users to the login page before protected content", async ({ page }) => {
  await page.goto("/dashboard");

  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
});

test("shows a safe login error and does not create token cookies", async ({ page, context }) => {
  await page.route("**/api/auth/login", (route) => route.fulfill({
    status: 401,
    contentType: "application/json",
    body: JSON.stringify({ error: { code: "invalid_credentials", message: "Username or password is incorrect." } }),
  }));
  await page.goto("/login");
  await page.getByLabel("Username").fill("unknown-researcher");
  await page.getByLabel("Password").fill("incorrect-password");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page.locator(".form-error")).toHaveText("Username or password is incorrect.");
  await expect(page).toHaveURL(/\/login$/);
  expect(await context.cookies()).toEqual([]);
});

test("completes login into the private workspace and keeps the access cookie HttpOnly", async ({ page, context }) => {
  await page.route("**/api/auth/login", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    headers: { "set-cookie": "aerodk_access=e2e-access; Path=/; HttpOnly; SameSite=Lax" },
    body: JSON.stringify({ ok: true }),
  }));
  await page.route("**/api/auth/session", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ id: 7, username: "researcher", email: "researcher@example.test", first_name: "Rae", last_name: "Orbit", role: "researcher" }),
  }));
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({
      counts: { satellites: 20, orbitalObservations: 3926, spaceWeather: 365, datasets: 0, models: 0, predictions: 0, trainingJobs: 0 },
      unavailable: [],
      activities: [],
    }),
  }));
  await page.goto("/login");
  await page.getByLabel("Username").fill("researcher");
  await page.getByLabel("Password").fill("valid-test-password");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole("navigation", { name: "Workspace navigation" })).toBeVisible();
  await expect(page.getByText("Rae", { exact: true })).toBeVisible();
  await expect(page.getByText("3,926", { exact: true })).toBeVisible();
  const accessCookie = (await context.cookies()).find((cookie) => cookie.name === "aerodk_access");
  expect(accessCookie?.httpOnly).toBe(true);
  expect(accessCookie?.sameSite).toBe("Lax");
});

test("blocks a mismatched registration password before calling the API", async ({ page }) => {
  let registrationRequests = 0;
  await page.route("**/api/auth/register", async (route) => {
    registrationRequests += 1;
    await route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify({ ok: true }) });
  });
  await page.goto("/register");
  await page.getByLabel("Username").fill("new-researcher");
  await page.getByLabel("Email").fill("new-researcher@example.test");
  await page.getByLabel("Password", { exact: true }).fill("long-enough-password");
  await page.getByLabel("Confirm password").fill("different-password-value");
  await page.getByRole("button", { name: "Create account" }).click();

  await expect(page.locator(".form-error")).toHaveText("The passwords do not match.");
  expect(registrationRequests).toBe(0);
});

test("signs out and returns to the public login page", async ({ page, context }) => {
  await context.addCookies([{ name: "aerodk_access", value: "e2e-access", url: "http://127.0.0.1:3100", httpOnly: true, sameSite: "Lax" }]);
  await page.route("**/api/auth/session", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ id: 7, username: "researcher", email: "researcher@example.test", first_name: "Rae", last_name: "Orbit", role: "researcher" }),
  }));
  await page.route("**/api/dashboard/overview", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ counts: { satellites: 20, orbitalObservations: 3926, spaceWeather: 365, datasets: 0, models: 0, predictions: 0, trainingJobs: 0 }, unavailable: [], activities: [] }),
  }));
  await page.route("**/api/auth/logout", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    headers: { "set-cookie": "aerodk_access=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0" },
    body: JSON.stringify({ ok: true }),
  }));
  await page.goto("/dashboard");
  await page.getByRole("button", { name: "Sign out" }).click();

  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  expect(await context.cookies()).toEqual([]);
});
