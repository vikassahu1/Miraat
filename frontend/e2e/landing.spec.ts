import { expect, test } from "@playwright/test";

import { mockApi } from "./api-mock";

test.beforeEach(async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
});

test("picking a feeling changes the example conversation", async ({ page }) => {
  const worry = page.getByRole("button", { name: "I can't stop worrying" });
  await expect(page.getByText("Nine questions about low mood")).toBeVisible();

  await worry.click();

  await expect(worry).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("Seven questions about worry")).toBeVisible();
  await expect(page.getByText("Nine questions about low mood")).toHaveCount(0);
});

test("the example score follows the published ranges", async ({ page }) => {
  const slider = page.getByRole("slider", { name: "Move the slider to try a PHQ-9 score" });

  for (const [score, band] of [
    ["4", "minimal"],
    ["5", "mild"],
    ["14", "moderate"],
    ["19", "moderately severe"],
    ["27", "severe"],
  ]) {
    await slider.fill(score);
    await expect(page.getByText(`A score of ${score} is in the ${band} range.`)).toBeVisible();
  }
});

test("the phone menu opens a page and closes", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("dialog").getByRole("link", { name: "About" }).click();

  await expect(page).toHaveURL("/about");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});
