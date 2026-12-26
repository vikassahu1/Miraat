import { expect, test } from "@playwright/test";

import { mockApi } from "./api-mock";

const STATES: Record<string, "intake" | "instrument"> = {
  "/check-in": "intake",
  "/check-in/questionnaire": "instrument",
};
const PAGES = ["/", "/start", "/help", "/about", "/check-in", "/check-in/questionnaire", "/account", "/history"];

for (const [name, width, height] of [
  ["phone", 360, 740],
  ["tablet", 768, 1024],
] as const) {
  test.describe(name, () => {
    test.use({ viewport: { width, height } });

    for (const path of PAGES) {
      test(`${path} does not scroll sideways`, async ({ page }) => {
        await mockApi(page, { state: STATES[path] ?? "consent" });
        await page.goto(path);
        await page.getByRole("heading", { level: 1 }).waitFor({ state: "attached" });

        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        expect(overflow).toBeLessThanOrEqual(0);
      });
    }
  });
}
