import { test } from "@playwright/test";

import { mockApi } from "./api-mock";
import { expectNoSeriousViolations } from "./helpers";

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

        await expectNoSeriousViolations(page);
      });
    }
  });
}
