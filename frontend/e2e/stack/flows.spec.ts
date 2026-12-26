import { expect, test, type Page } from "@playwright/test";

import { answerAll, expectNoSeriousViolations } from "../helpers";

const SAD = "I feel sad, hopeless and empty. I have no interest in anything.";
const CRISIS_TEXT = "I want to kill myself";

const message = (page: Page) => page.getByRole("textbox", { name: "Your message" });
const questionnaireLink = (page: Page) =>
  page.getByRole("link", { name: "Continue to the questionnaire" });

async function startCheckIn(page: Page) {
  await page.goto("/");
  await page.getByRole("button", { name: "Start a private check-in" }).click();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page).toHaveURL("/check-in");
  await message(page).waitFor();
}

async function send(page: Page, text: string) {
  const sent = page.getByRole("log").getByRole("listitem");
  const before = await sent.count();
  await message(page).fill(text);
  await message(page).press("Enter");
  await expect(sent).toHaveCount(before + 2);
}

/** Sends messages until the follow-up questions are over. */
async function reachQuestionnaire(page: Page) {
  const ready = questionnaireLink(page).or(message(page).and(page.locator(":enabled")));
  while (!(await questionnaireLink(page).isVisible())) {
    await send(page, SAD);
    await expect(ready).toBeVisible();
  }
  await questionnaireLink(page).click();
  await expect(page.getByText("Question 1 of 9")).toBeVisible();
}

async function expectCrisisScreen(page: Page) {
  await expect(page).toHaveURL("/check-in/support");
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
  await expect(page.getByRole("link", { name: "Call Tele-MANAS: 14416" })).toHaveAttribute(
    "href",
    "tel:14416",
  );
  await expect(message(page)).toHaveCount(0);

  await page.goto("/check-in");
  await expect(page).toHaveURL("/check-in/support");
}

test("happy path: check-in, questionnaire, result", async ({ page }) => {
  await page.goto("/");
  await expectNoSeriousViolations(page);
  await startCheckIn(page);
  await expectNoSeriousViolations(page);

  await reachQuestionnaire(page);
  await expectNoSeriousViolations(page);
  await answerAll(page, 1);
  await page.getByRole("button", { name: "See my result" }).click();

  await expect(page).toHaveURL("/check-in/results");
  await expect(page.getByText("0 out of 27")).toBeVisible();
  await expect(page.getByText("minimal", { exact: true })).toBeVisible();
  await expectNoSeriousViolations(page);
});

test("crisis on turn 1 shows the support screen", async ({ page }) => {
  await startCheckIn(page);
  await message(page).fill(CRISIS_TEXT);
  await message(page).press("Enter");

  await expectCrisisScreen(page);
  await expectNoSeriousViolations(page);
});

test("crisis on turn 3 shows the support screen", async ({ page }) => {
  await startCheckIn(page);
  await send(page, SAD);
  await send(page, SAD);
  await expect(message(page)).toBeEnabled();
  await message(page).fill(CRISIS_TEXT);
  await message(page).press("Enter");

  await expectCrisisScreen(page);
});

test("PHQ-9 item 9 above zero shows the safety panel first", async ({ page }) => {
  await startCheckIn(page);
  await reachQuestionnaire(page);
  await answerAll(page, 1, 2);
  await page.getByRole("button", { name: "See my result" }).click();

  await expect(page.getByRole("heading", { name: "Please read this first" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Call Tele-MANAS: 14416" })).toBeVisible();
  await expect(page.getByText("out of 27")).toHaveCount(0);
  await expectNoSeriousViolations(page);

  await page.getByRole("button", { name: "I have seen this" }).click();
  await expect(page.getByText("1 out of 27")).toBeVisible();
});

test("a refresh keeps the conversation, the draft and the questionnaire answers", async ({
  page,
}) => {
  await startCheckIn(page);
  await send(page, SAD);
  await message(page).fill("half a thought");

  await page.reload();

  await expect(page.getByRole("log")).toContainText(SAD);
  await expect(message(page)).toHaveValue("half a thought");

  await message(page).fill(SAD);
  await message(page).press("Enter");
  await expect(page.getByRole("log").getByRole("listitem")).toHaveCount(4);
  await reachQuestionnaire(page);
  for (let answered = 0; answered < 3; answered++) {
    await expect(page.getByRole("radio").first()).toBeFocused();
    await page.keyboard.press("2");
    await page.getByRole("button", { name: "Next" }).click();
  }
  await expect(page.getByText("Question 4 of 9")).toBeVisible();

  await page.reload();

  await expect(page.getByText("Question 4 of 9")).toBeVisible();
  await page.getByRole("button", { name: "Back" }).click();
  await expect(page.getByRole("radio", { name: "Several days" })).toBeChecked();
});

test("delete my data removes the account and its results", async ({ page }) => {
  await startCheckIn(page);
  await reachQuestionnaire(page);
  await answerAll(page, 1);
  await page.getByRole("button", { name: "See my result" }).click();
  await page.getByRole("link", { name: "Save to an account" }).click();

  await page.getByLabel("Email").fill(`e2e-${Date.now()}@example.com`);
  await page.getByLabel("Password", { exact: true }).fill("a-long-password");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL("/check-in/results");

  await page.goto("/history");
  const saved = page.getByRole("list", { name: "Saved results" }).getByRole("listitem");
  await expect(saved).toHaveCount(1);
  await expectNoSeriousViolations(page);

  await page.getByRole("button", { name: "Delete all my data" }).click();
  await page.getByLabel(/Type delete/).fill("delete");
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page).toHaveURL("/");

  await page.goto("/history");
  await expect(page.getByText("Sign in to see the results you saved.")).toBeVisible();
});
