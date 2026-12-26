import { expect, test } from "@playwright/test";

import { mockApi } from "./api-mock";

test("landing, consent and continue lead to the check-in", async ({ page }) => {
  await mockApi(page);

  await page.goto("/");
  await page.getByRole("button", { name: "Start a private check-in" }).click();

  await expect(page).toHaveURL("/start");
  await expect(page.getByRole("heading", { name: "Before you start" })).toBeFocused();

  const continueButton = page.getByRole("button", { name: "Continue" });
  await expect(continueButton).toBeDisabled();
  await page.getByRole("checkbox", { name: "I have read this and want to continue." }).check();
  await continueButton.click();

  await expect(page).toHaveURL("/check-in");
});

test("declining consent returns to the landing page", async ({ page }) => {
  await mockApi(page);

  await page.goto("/start");
  await page.getByRole("link", { name: "No thanks" }).click();

  await expect(page).toHaveURL("/");
});

test("a failed start shows an inline error and can be retried", async ({ page }) => {
  await mockApi(page);
  let attempts = 0;
  await page.route("**/api/sessions", async (route) => {
    attempts += 1;
    if (attempts === 1) {
      return route.fulfill({ status: 500, json: { detail: "boom" } });
    }
    return route.fallback();
  });

  await page.goto("/");
  await page.getByRole("button", { name: "Start a private check-in" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "That did not work" })).toBeVisible();
  await expect(page.getByText("boom")).toHaveCount(0);

  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page).toHaveURL("/start");
});

test("the emergency number is listed first and the region can change", async ({ page }) => {
  await mockApi(page);

  await page.goto("/help");
  const names = page.getByRole("list", { name: "Helplines" }).getByRole("heading", { level: 2 });
  await expect(names.first()).toHaveText("Emergency services");

  await page.getByLabel("Where are you?").selectOption("international");
  await expect(names).toHaveText(["Find A Helpline"]);
});
