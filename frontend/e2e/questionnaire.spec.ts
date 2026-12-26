import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { mockApi, PHQ9_ITEMS } from "./api-mock";

const NEXT = { name: "Next" };

/** Picks the option with this number on every question, then opens the review. */
async function answerAll(page: Page, option: number, last = option) {
  for (let index = 0; index < PHQ9_ITEMS.length; index++) {
    await expect(page.getByRole("heading", { name: PHQ9_ITEMS[index] })).toBeVisible();
    await expect(page.getByRole("radio").first()).toBeFocused();
    await page.keyboard.press(String(index === PHQ9_ITEMS.length - 1 ? last : option));
    await page.getByRole("button", { name: index === PHQ9_ITEMS.length - 1 ? "Review answers" : "Next" }).click();
  }
}

async function expectNoSeriousViolations(page: Page) {
  // Contrast is measured on the colour at that moment, so let hover and fade transitions end.
  await page.mouse.move(0, 0);
  await page.waitForFunction(() => document.getAnimations().length === 0);
  const { violations } = await new AxeBuilder({ page }).analyze();
  const serious = violations.filter(({ impact }) => impact === "serious" || impact === "critical");
  expect(serious.map(({ id, nodes }) => `${id}: ${nodes.map((n) => n.target)}`)).toEqual([]);
}

test("the lowest answers give a score of 0 and the minimal band", async ({ page }) => {
  await mockApi(page, { state: "instrument" });
  await page.goto("/check-in/questionnaire");
  await expect(page.getByText("Question 1 of 9")).toBeVisible();
  await expect(page.getByText(/Over the last 2 weeks/)).toBeVisible();

  await answerAll(page, 1);
  await expect(page.getByRole("heading", { name: "Check your answers" })).toBeVisible();
  await page.getByRole("button", { name: "See my result" }).click();

  await expect(page).toHaveURL("/check-in/results");
  await expect(page.getByText("0 out of 27")).toBeVisible();
  await expect(page.getByText("minimal", { exact: true })).toBeVisible();
  await expect(page.getByText("Please read this first")).toHaveCount(0);
});

test("the wording comes from the API", async ({ page }) => {
  await mockApi(page, { state: "instrument" });
  await page.goto("/check-in/questionnaire");

  await expect(page.getByRole("heading", { name: PHQ9_ITEMS[0], level: 2 })).toBeVisible();
  for (const label of ["Not at all", "Several days", "More than half the days", "Nearly every day"]) {
    await expect(page.getByRole("radio", { name: label })).toBeVisible();
  }
});

test("Next waits for an answer and Back keeps it", async ({ page }) => {
  await mockApi(page, { state: "instrument" });
  await page.goto("/check-in/questionnaire");
  await expect(page.getByRole("button", NEXT)).toBeDisabled();
  await expect(page.getByRole("button", { name: "Back" })).toBeDisabled();

  await page.keyboard.press("3");
  await expect(page.getByRole("button", NEXT)).toBeEnabled();
  await page.keyboard.press("Enter");
  await expect(page.getByText("Question 2 of 9")).toBeVisible();
  await page.getByRole("button", { name: "Back" }).click();

  await expect(page.getByRole("radio", { name: "More than half the days" })).toBeChecked();
});

test("answers survive a refresh", async ({ page }) => {
  const api = await mockApi(page, { state: "instrument" });
  await page.goto("/check-in/questionnaire");
  await expect(page.getByText("Question 1 of 9")).toBeVisible();
  for (let answered = 0; answered < 3; answered++) {
    await page.keyboard.press("2");
    await page.getByRole("button", NEXT).click();
  }
  await expect(page.getByText("Question 4 of 9")).toBeVisible();
  expect(Object.keys(api.answers)).toEqual(["1", "2", "3"]);

  await page.reload();

  await expect(page.getByText("Question 4 of 9")).toBeVisible();
  await page.getByRole("button", { name: "Back" }).click();
  await expect(page.getByRole("radio", { name: "Several days" })).toBeChecked();
});

test("a failed save shows an inline error and can be retried", async ({ page }) => {
  await mockApi(page, { state: "instrument" });
  let failures = 1;
  await page.route("**/questionnaire/items/1", async (route) => {
    if (failures-- > 0) {
      return route.fulfill({ status: 500, json: { detail: "boom" } });
    }
    return route.fallback();
  });
  await page.goto("/check-in/questionnaire");
  await expect(page.getByText("Question 1 of 9")).toBeVisible();

  await page.keyboard.press("1");
  await expect(page.getByText("Your answer was not saved.")).toBeVisible();
  await expect(page.getByRole("button", NEXT)).toBeDisabled();
  await page.getByRole("button", { name: "Try again" }).click();

  await expect(page.getByRole("button", NEXT)).toBeEnabled();
});

test("an answer to question 9 above zero shows the safety panel first", async ({ page }) => {
  await mockApi(page, { state: "instrument" });
  await page.goto("/check-in/questionnaire");
  await answerAll(page, 1, 2);
  await page.getByRole("button", { name: "See my result" }).click();

  await expect(page.getByRole("heading", { name: "Please read this first" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Call Tele-MANAS: 14416" })).toHaveAttribute(
    "href",
    "tel:14416",
  );
  await expect(page.getByText("1 out of 27")).toHaveCount(0);

  await page.getByRole("button", { name: "I have seen this" }).click();
  await expect(page.getByText("1 out of 27")).toBeVisible();
});

test("the PDF downloads", async ({ page }) => {
  await mockApi(page, { state: "instrument" });
  await page.goto("/check-in/questionnaire");
  await answerAll(page, 1);
  await page.getByRole("button", { name: "See my result" }).click();

  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download PDF" }).click();

  // The browser fetches downloads outside the mocked API, so only the address is checked here.
  expect((await download).url()).toMatch(/\/api\/results\/[\w-]+\/pdf$/);
});

test("a signed-in person can delete the result after confirming", async ({ page }) => {
  const api = await mockApi(page, { state: "instrument", signedIn: true });
  await page.goto("/check-in/questionnaire");
  await answerAll(page, 1);
  await page.getByRole("button", { name: "See my result" }).click();
  await page.getByRole("button", { name: "Delete this result" }).click();

  await expect(page.getByRole("dialog", { name: "Delete this result?" })).toBeVisible();
  await page.getByRole("button", { name: "Keep it" }).click();
  expect(api.requests).not.toContain("DELETE /api/me/results/0b6f7f5e-6c0d-4a53-8a3c-5d6f1a7e9c22");

  await page.getByRole("button", { name: "Delete this result" }).click();
  await page.getByRole("button", { name: "Delete", exact: true }).click();

  await expect(page).toHaveURL("/");
});

test("someone without an account is offered one", async ({ page }) => {
  await mockApi(page, { state: "instrument" });
  await page.goto("/check-in/questionnaire");
  await answerAll(page, 1);
  await page.getByRole("button", { name: "See my result" }).click();

  await expect(page.getByRole("link", { name: "Save to an account" })).toHaveAttribute(
    "href",
    "/account?claim=1",
  );
  await expect(page.getByRole("button", { name: "Start over" })).toBeVisible();
});

test("a session in another state is sent where it belongs", async ({ page }) => {
  await mockApi(page, { state: "intake" });
  await page.goto("/check-in/questionnaire");
  await expect(page).toHaveURL("/check-in");
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`questionnaire and results have no serious violations in ${colorScheme} mode`, async ({
    page,
  }) => {
    await page.emulateMedia({ colorScheme });
    await mockApi(page, { state: "instrument" });
    await page.goto("/check-in/questionnaire");
    await expect(page.getByText("Question 1 of 9")).toBeVisible();
    await expectNoSeriousViolations(page);

    await answerAll(page, 2, 2);
    await expectNoSeriousViolations(page);

    await page.getByRole("button", { name: "See my result" }).click();
    await expect(page.getByRole("heading", { name: "Please read this first" })).toBeVisible();
    await expectNoSeriousViolations(page);
    await page.getByRole("button", { name: "I have seen this" }).click();
    await expect(page.getByText("9 out of 27")).toBeVisible();
    await expectNoSeriousViolations(page);
  });
}
