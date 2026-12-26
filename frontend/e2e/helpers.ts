import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

import { PHQ9_ITEMS } from "./api-mock";

/** Picks the option with this number on every question, then opens the review. */
export async function answerAll(page: Page, option: number, last = option) {
  for (let index = 0; index < PHQ9_ITEMS.length; index++) {
    await expect(page.getByRole("heading", { name: PHQ9_ITEMS[index] })).toBeVisible();
    await expect(page.getByRole("radio").first()).toBeFocused();
    await page.keyboard.press(String(index === PHQ9_ITEMS.length - 1 ? last : option));
    await page.getByRole("button", { name: index === PHQ9_ITEMS.length - 1 ? "Review answers" : "Next" }).click();
  }
}

export async function expectNoSeriousViolations(page: Page) {
  // Contrast is measured on the colour at that moment, so let hover and fade transitions end.
  await page.mouse.move(0, 0);
  // Animations tied to scrolling never end, so only timed ones count.
  await page.waitForFunction(() =>
    document
      .getAnimations()
      .every(({ timeline, playState }) => timeline !== document.timeline || playState === "finished"),
  );
  const { violations } = await new AxeBuilder({ page }).analyze();
  const serious = violations.filter(({ impact }) => impact === "serious" || impact === "critical");
  expect(serious.map(({ id, nodes }) => `${id}: ${nodes.map((n) => n.target)}`)).toEqual([]);
}
