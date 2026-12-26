import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { mockApi, type Reply } from "./api-mock";

const QUESTION: Reply = { state: "refine", message: "How has your sleep been?" };
const DONE: Reply = { state: "instrument", message: "I have a few short questions for you next." };
const CRISIS: Reply = { state: "crisis", message: "You deserve support from a person." };

const box = (page: Page) => page.getByRole("textbox", { name: "Your message" });

async function send(page: Page, text: string) {
  await box(page).fill(text);
  await box(page).press("Enter");
}

async function expectNoSeriousViolations(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  const serious = violations.filter(
    ({ impact }) => impact === "serious" || impact === "critical",
  );
  expect(serious.map(({ id, nodes }) => `${id}: ${nodes.map((n) => n.target)}`)).toEqual([]);
}

test("two turns lead to the questionnaire", async ({ page }) => {
  await mockApi(page, { state: "intake", replies: [QUESTION, DONE] });
  await page.goto("/check-in");

  await send(page, "I have been feeling low");
  await expect(page.getByRole("log")).toContainText(QUESTION.message);
  await expect(page.getByText("Clarifying (1 of up to 6)")).toBeVisible();
  await page.getByRole("button", { name: "Why this question?" }).click();
  await expect(page.getByText("which standard questionnaire fits")).toBeVisible();

  await send(page, "Badly, most nights");
  await expect(page.getByRole("link", { name: "Continue to the questionnaire" })).toBeVisible();
  await expect(box(page)).toHaveCount(0);
  await expect(page.getByRole("log").getByRole("listitem")).toHaveCount(4);
});

test("Shift and Enter adds a line without sending", async ({ page }) => {
  await mockApi(page, { state: "intake" });
  await page.goto("/check-in");

  await box(page).fill("first");
  await box(page).press("Shift+Enter");

  await expect(box(page)).toHaveValue("first\n");
});

for (const [name, replies] of [
  ["the first turn", [CRISIS]],
  ["the third turn", [QUESTION, QUESTION, CRISIS]],
] as const) {
  test(`a crisis on ${name} leaves no way back to the conversation`, async ({ page }) => {
    await mockApi(page, { state: "intake", replies: [...replies] });
    await page.goto("/check-in");

    for (const [index] of replies.entries()) {
      await send(page, `message ${index}`);
      await expect(page.getByRole("log").or(page.getByText(CRISIS.message))).toBeVisible();
      if (index < replies.length - 1) {
        await expect(box(page)).toBeEnabled();
      }
    }

    await expect(page).toHaveURL("/check-in/support");
    await expect(page.getByText(CRISIS.message)).toBeVisible();
    await expect(page.getByRole("link", { name: "Call Tele-MANAS: 14416" })).toHaveAttribute("href", "tel:14416");
    await expect(box(page)).toHaveCount(0);

    await page.goto("/check-in");
    await expect(page).toHaveURL("/check-in/support");
    await expect(box(page)).toHaveCount(0);
  });
}

test("ending a crisis session returns to the landing page", async ({ page }) => {
  await mockApi(page, { state: "intake", replies: [CRISIS] });
  await page.goto("/check-in");
  await send(page, "message");

  await page.getByRole("button", { name: "End session" }).click();

  await expect(page).toHaveURL("/");
});

test("a refresh restores the conversation and the unsent draft", async ({ page }) => {
  await mockApi(page, { state: "intake", replies: [QUESTION] });
  await page.goto("/check-in");
  await send(page, "I have been feeling low");
  await expect(page.getByRole("log")).toContainText(QUESTION.message);
  await box(page).fill("half a thought");

  await page.reload();

  await expect(page.getByRole("log")).toContainText("I have been feeling low");
  await expect(page.getByRole("log")).toContainText(QUESTION.message);
  await expect(box(page)).toHaveValue("half a thought");
});

test("a failed message is retried with the same key", async ({ page }) => {
  const api = await mockApi(page, { state: "intake", replies: [QUESTION], failures: 1 });
  await page.goto("/check-in");

  await send(page, "I have been feeling low");
  await expect(page.getByText("Your message was not sent.")).toBeVisible();
  await page.getByRole("button", { name: "Try again" }).click();

  await expect(page.getByRole("log")).toContainText(QUESTION.message);
  await expect(page.getByRole("log").getByRole("listitem")).toHaveCount(2);
  expect(api.turnKeys).toHaveLength(2);
  expect(api.turnKeys[1]).toBe(api.turnKeys[0]);
});

test("an offer of two screenings shows both as buttons", async ({ page }) => {
  const offer: Reply = {
    state: "refine",
    message: "Which feels closer?",
    choices: ["depression", "anxiety"],
  };
  await mockApi(page, { state: "intake", replies: [offer, DONE] });
  await page.goto("/check-in");
  await send(page, "both, I think");

  await expect(box(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Low mood" })).toBeVisible();
  await page.getByRole("button", { name: "Worry and anxiety" }).click();

  await expect(page.getByRole("link", { name: "Continue to the questionnaire" })).toBeVisible();
});

test("out of scope points to help and a new start", async ({ page }) => {
  const reply: Reply = { state: "out_of_scope", message: "Miraat can't screen for this." };
  await mockApi(page, { state: "intake", replies: [reply] });
  await page.goto("/check-in");
  await send(page, "something else");

  await expect(page.getByRole("link", { name: "Find someone to talk to" })).toBeVisible();
  await expect(box(page)).toHaveCount(0);
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`check-in and support have no serious violations in ${colorScheme} mode`, async ({
    page,
  }) => {
    await page.emulateMedia({ colorScheme });
    await mockApi(page, { state: "intake", replies: [QUESTION, CRISIS] });
    await page.goto("/check-in");
    await box(page).waitFor();
    await expectNoSeriousViolations(page);

    await send(page, "I have been feeling low");
    await expect(page.getByRole("log")).toContainText(QUESTION.message);
    await expect(box(page)).toBeEnabled();
    await expectNoSeriousViolations(page);

    await send(page, "message");
    await page.getByRole("list", { name: "Helplines" }).waitFor();
    await expectNoSeriousViolations(page);
  });
}
