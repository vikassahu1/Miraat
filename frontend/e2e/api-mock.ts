import type { Page } from "@playwright/test";

const SESSION_ID = "6f1f3e0e-3b0a-4f6e-9a55-2f4a6d0c1b11";
const MAX_TURNS = 6;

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

export type Reply = {
  message: string;
  state: "refine" | "instrument" | "crisis" | "out_of_scope";
  choices?: string[];
};

type Options = {
  state?: "consent" | "intake";
  /** What the server answers to each turn, in order. */
  replies?: Reply[];
  /** How many turn requests fail before one is accepted. */
  failures?: number;
};

/** Answers the API calls these pages make, keeping one session, so the tests need no backend. */
export async function mockApi(page: Page, options: Options = {}) {
  const { replies = [] } = options;
  let failures = options.failures ?? 0;
  const session = {
    id: SESSION_ID,
    state: options.state ?? ("consent" as string),
    turns_used: 0,
    max_turns: MAX_TURNS,
    turns: [] as { role: string; content: string }[],
    choices: [] as string[],
    result_id: null,
  };
  const turnKeys: (string | undefined)[] = [];

  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();

    if (pathname === "/api/helplines") {
      return route.fulfill({ json: HELPLINES });
    }
    if (pathname === "/api/sessions" && method === "POST") {
      Object.assign(session, { state: "consent", turns_used: 0, turns: [], choices: [] });
      return route.fulfill({ status: 201, json: session });
    }
    if (pathname === "/api/sessions/current") {
      return route.fulfill({ json: session });
    }
    if (pathname === `/api/sessions/${SESSION_ID}/consent`) {
      session.state = "intake";
      return route.fulfill({ json: session });
    }
    if (pathname === `/api/sessions/${SESSION_ID}/events`) {
      return route.fulfill({
        contentType: "text/event-stream",
        body: "event: safety\ndata: {}\n\nevent: done\ndata: {}\n\n",
      });
    }
    if (pathname === `/api/sessions/${SESSION_ID}/turns`) {
      turnKeys.push(request.headers()["idempotency-key"]);
      if (failures > 0) {
        failures -= 1;
        return route.fulfill({ status: 500, json: { detail: "boom" } });
      }
      const reply = replies.shift();
      if (!reply) {
        return route.fulfill({ status: 500, json: { detail: "no reply left" } });
      }
      const { text, choice } = request.postDataJSON();
      if (text) {
        session.turns.push({ role: "user", content: text });
        session.turns_used += 1;
      }
      session.turns.push({ role: "assistant", content: reply.message });
      session.state = reply.state;
      session.choices = choice ? [] : (reply.choices ?? []);
      return route.fulfill({
        json: {
          assistant_message: reply.message,
          state: session.state,
          turns_used: session.turns_used,
          max_turns: MAX_TURNS,
          resources_banner: false,
          helplines: reply.state === "crisis" ? HELPLINES : [],
          choices: session.choices,
          degraded: false,
        },
      });
    }
    if (pathname === "/api/auth/me") {
      return route.fulfill({
        json: { authenticated: false, email: null },
        headers: { "set-cookie": "miraat_csrf=test-token; Path=/" },
      });
    }
    return route.fulfill({ status: 404, json: { detail: "not mocked" } });
  });

  return { turnKeys };
}
