import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

import { mockApi } from "./api-mock";

const PAGES = ["/", "/start", "/help", "/about", "/account", "/history"];

for (const colorScheme of ["light", "dark"] as const) {
  test.describe(`${colorScheme} mode`, () => {
    test.use({ colorScheme });

    for (const path of PAGES) {
      test(`${path} has no serious accessibility violations`, async ({ page }) => {
        await mockApi(page);
        await page.goto(path);
        await page.getByRole("heading", { level: 1 }).waitFor();
        if (path === "/help") {
          await page.getByRole("list", { name: "Helplines" }).waitFor();
        }

        const { violations } = await new AxeBuilder({ page }).analyze();
        const serious = violations.filter(({ impact }) => impact === "serious" || impact === "critical");

        expect(serious.map(({ id, nodes }) => `${id}: ${nodes.map((n) => n.target).join(" | ")}`)).toEqual([]);
      });
    }
  });
}
