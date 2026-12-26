import type { Page } from "@playwright/test";

const SESSION_ID = "6f1f3e0e-3b0a-4f6e-9a55-2f4a6d0c1b11";

const SESSION = {
  id: SESSION_ID,
  state: "consent",
  turns_used: 0,
  max_turns: 6,
  turns: [],
  choices: [],
  result_id: null,
};

const HELPLINES = [
  {
    name: "Tele-MANAS",
    region: "india",
    description: "Government of India mental health helpline, toll free.",
    number: "14416",
    alternative_number: "1800-89-14416",
    source_url: "https://example.org/tele-manas",
    verified_on: "2026-12-13",
  },
  {
    name: "Emergency services",
    region: "india",
    description: "India's single emergency number, for immediate danger.",
    number: "112",
    source_url: "https://example.org/emergency",
    verified_on: "2026-12-13",
  },
  {
    name: "Find A Helpline",
    region: "international",
    description: "Lists helplines by country.",
    website: "https://findahelpline.com",
    source_url: "https://findahelpline.com/",
    verified_on: "2026-12-13",
  },
];

/** Answers the API calls these pages make, so the tests need no backend. */
export async function mockApi(page: Page) {
  await page.route("**/api/**", async (route) => {
    const { pathname } = new URL(route.request().url());
    const method = route.request().method();

    if (pathname === "/api/helplines") {
      return route.fulfill({ json: HELPLINES });
    }
    if (pathname === "/api/sessions" && method === "POST") {
      return route.fulfill({ status: 201, json: SESSION });
    }
    if (pathname === "/api/sessions/current") {
      return route.fulfill({ json: SESSION });
    }
    if (pathname === `/api/sessions/${SESSION_ID}/consent`) {
      return route.fulfill({ json: { ...SESSION, state: "intake" } });
    }
    if (pathname === "/api/auth/me") {
      return route.fulfill({
        json: { authenticated: false, email: null },
        headers: { "set-cookie": "miraat_csrf=test-token; Path=/" },
      });
    }
    return route.fulfill({ status: 404, json: { detail: "not mocked" } });
  });
}
