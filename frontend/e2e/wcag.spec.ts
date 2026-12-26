import { expect, test, type Page } from "@playwright/test";

import { mockApi } from "./api-mock";

type PageCase = { path: string; state: "consent" | "intake" | "instrument" };

const PAGES: PageCase[] = [
  { path: "/", state: "consent" },
  { path: "/start", state: "consent" },
  { path: "/help", state: "consent" },
  { path: "/about", state: "consent" },
  { path: "/check-in", state: "intake" },
  { path: "/check-in/questionnaire", state: "instrument" },
  { path: "/account", state: "consent" },
  { path: "/history", state: "consent" },
];
const MIN_TARGET_PX = 24;
const CONTROLS = "button, input, textarea, select, [role=radio], a[href]";

async function open(page: Page, { path, state }: PageCase) {
  await mockApi(page, { state });
  await page.goto(path);
  await page.getByRole("heading", { level: 1 }).waitFor({ state: "attached" });
}

for (const pageCase of PAGES) {
  test(`${pageCase.path}: controls are at least 24 px`, async ({ page }) => {
    await open(page, pageCase);

    // A checkbox or radio is also activated by its label, so the label's size counts.
    const tooSmall = await page.evaluate(
      ({ controls, min }) =>
        [...document.querySelectorAll<HTMLElement>(controls)]
          .filter((element) => element.getAttribute("aria-hidden") !== "true")
          .filter((element) => !element.closest("p, li > span") || element.matches("button, input"))
          .map((element) => {
            const toggle = element.matches("[role=radio], [role=checkbox]");
            const label =
              element.closest("label") ?? document.querySelector(`label[for="${element.id}"]`);
            const target = (toggle && label) || element;
            return { name: element.outerHTML.slice(0, 80), rect: target.getBoundingClientRect() };
          })
          .filter(({ rect }) => rect.width > 0 && (rect.width < min || rect.height < min))
          .map(({ name }) => name),
      { controls: CONTROLS, min: MIN_TARGET_PX },
    );

    expect(tooSmall).toEqual([]);
  });

  test(`${pageCase.path}: fits 320 px wide without sideways scroll`, async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 640 });
    await open(page, pageCase);

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
  });
}

test("reduced motion turns transitions off", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await open(page, PAGES[0]);

  const durations = await page.evaluate(() =>
    [...document.querySelectorAll("a, button")].map(
      (element) => getComputedStyle(element).transitionDuration,
    ),
  );

  expect(durations.length).toBeGreaterThan(0);
  expect(durations.every((value) => value.split(", ").every((part) => parseFloat(part) < 0.001))).toBe(true);
});

test("every page shows a focus ring on the first Tab stop", async ({ page }) => {
  for (const pageCase of PAGES) {
    await open(page, pageCase);
    await page.keyboard.press("Tab");
    // The questionnaire focuses its first answer, so Tab can leave the page before it wraps round.
    if (await page.evaluate(() => document.activeElement === document.body)) {
      await page.keyboard.press("Tab");
    }

    const outline = await page.evaluate(() => {
      const style = getComputedStyle(document.activeElement as Element);
      return `${style.outlineStyle} ${style.boxShadow}`;
    });
    expect(outline, pageCase.path).not.toMatch(/^none none$/);
  }
});
