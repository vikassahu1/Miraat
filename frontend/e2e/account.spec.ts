import { expect, test, type Page } from "@playwright/test";

import { mockApi, TAKEN_EMAIL, WRONG_PASSWORD } from "./api-mock";
import { answerAll, expectNoSeriousViolations } from "./helpers";

async function finishCheckIn(page: Page) {
  await page.goto("/check-in/questionnaire");
  await answerAll(page, 1);
  await page.getByRole("button", { name: "See my result" }).click();
  await expect(page).toHaveURL("/check-in/results");
}

async function signUp(page: Page, email: string, password = "a-long-password") {
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
}

test("signing up after a check-in keeps the result in history", async ({ page }) => {
  await mockApi(page, { state: "instrument" });
  await finishCheckIn(page);

  await page.getByRole("link", { name: "Save to an account" }).click();
  await expect(page).toHaveURL("/account?claim=1");
  await signUp(page, "new@example.com");

  await expect(page).toHaveURL("/check-in/results");
  await page.goto("/history");
  const row = page.getByRole("list", { name: "Saved results" }).getByRole("listitem");
  await expect(row).toHaveCount(1);
  await expect(row).toContainText("PHQ-9");
  await expect(row).toContainText("minimal");
});

test("deleting a saved result removes it after confirming", async ({ page }) => {
  const api = await mockApi(page, { state: "instrument", signedIn: true });
  await finishCheckIn(page);
  await page.goto("/history");

  await page.getByRole("button", { name: /^Delete PHQ-9 result/ }).click();
  await page.getByRole("button", { name: "Keep it" }).click();
  await expect(page.getByRole("list", { name: "Saved results" })).toBeVisible();
  expect(api.requests.some((request) => request.startsWith("DELETE"))).toBe(false);

  await page.getByRole("button", { name: /^Delete PHQ-9 result/ }).click();
  await page.getByRole("button", { name: "Delete", exact: true }).click();

  await expect(page.getByRole("heading", { name: "Nothing saved yet" })).toBeVisible();
});

test("a saved result can be opened and its PDF linked", async ({ page }) => {
  await mockApi(page, { state: "instrument", signedIn: true });
  await finishCheckIn(page);
  await page.goto("/history");

  await expect(page.getByRole("link", { name: /^PDF/ })).toHaveAttribute(
    "href",
    /\/api\/results\/[\w-]+\/pdf$/,
  );
  await page.getByRole("link", { name: /^View/ }).click();

  await expect(page).toHaveURL(/\/history\/[\w-]+$/);
  await expect(page.getByText("0 out of 27")).toBeVisible();
});

test("signing out hides the history", async ({ page }) => {
  await mockApi(page, { state: "instrument", signedIn: true });
  await finishCheckIn(page);
  await page.goto("/history");
  await expect(page.getByRole("list", { name: "Saved results" })).toBeVisible();

  await page.goto("/account");
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL("/");
  await page.goto("/history");

  await expect(page.getByText("Sign in to see the results you saved.")).toBeVisible();
  await expect(page.getByRole("list", { name: "Saved results" })).toHaveCount(0);
});

test("a signed-out visitor to history sees no results and no data calls", async ({ page }) => {
  const api = await mockApi(page, { state: "instrument" });
  await page.goto("/history");

  await expect(page.getByRole("link", { name: "Sign in or create an account" })).toBeVisible();
  expect(api.requests.filter((request) => request.includes("/api/me"))).toEqual([]);
});

test("the form checks the email and password before sending", async ({ page }) => {
  const api = await mockApi(page);
  await page.goto("/account");

  await signUp(page, "not-an-email", "short");

  await expect(page.getByText("Enter a valid email address.")).toBeVisible();
  await expect(page.getByText("Use at least 10 characters.")).toBeVisible();
  await expect(page.getByLabel("Email")).toHaveAttribute("aria-invalid", "true");
  expect(api.requests.some((request) => request.includes("/api/auth/signup"))).toBe(false);
});

test("wrong sign-in details and a taken email show a plain message", async ({ page }) => {
  await mockApi(page);
  await page.goto("/account");

  await page.getByRole("button", { name: "I already have an account" }).click();
  await page.getByLabel("Email").fill("me@example.com");
  await page.getByLabel("Password", { exact: true }).fill(WRONG_PASSWORD);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText("The email or password is incorrect.")).toBeVisible();

  await page.getByRole("button", { name: "I need to create an account" }).click();
  await expect(page.getByText("The email or password is incorrect.")).toHaveCount(0);
  await signUp(page, TAKEN_EMAIL);
  await expect(page.getByText("We could not create this account.")).toBeVisible();
});

test("delete all my data needs the typed word", async ({ page }) => {
  await mockApi(page, { state: "instrument", signedIn: true });
  await finishCheckIn(page);
  await page.goto("/history");
  await expect(page.getByRole("link", { name: "Export my data" })).toHaveAttribute(
    "href",
    "/api/me/export",
  );

  await page.getByRole("button", { name: "Delete all my data" }).click();
  const confirm = page.getByRole("button", { name: "Delete everything" });
  await expect(confirm).toBeDisabled();
  await page.getByLabel(/Type delete/).fill("delete");
  await confirm.click();

  await expect(page).toHaveURL("/");
  await page.goto("/history");
  await expect(page.getByText("Sign in to see the results you saved.")).toBeVisible();
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`account and history have no serious violations in ${colorScheme} mode`, async ({
    page,
  }) => {
    await page.emulateMedia({ colorScheme });
    await mockApi(page, { state: "instrument" });
    await page.goto("/account");
    await expect(page.getByRole("heading", { name: "Create an account" })).toBeVisible();
    await expectNoSeriousViolations(page);

    await finishCheckIn(page);
    await page.goto("/account");
    await signUp(page, "new@example.com");
    await page.goto("/history");
    await expect(page.getByRole("list", { name: "Saved results" })).toBeVisible();
    await expectNoSeriousViolations(page);

    await page.getByRole("button", { name: /^Delete PHQ-9 result/ }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await expectNoSeriousViolations(page);
  });
}
