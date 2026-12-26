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

const RESULT_ID = "0b6f7f5e-6c0d-4a53-8a3c-5d6f1a7e9c22";
const STEM = "Over the last 2 weeks, how often have you been bothered by any of the following problems?";
const OPTIONS = [
  { label: "Not at all", score: 0 },
  { label: "Several days", score: 1 },
  { label: "More than half the days", score: 2 },
  { label: "Nearly every day", score: 3 },
];
export const PHQ9_ITEMS = [
  "Little interest or pleasure in doing things",
  "Feeling down, depressed, or hopeless",
  "Trouble falling or staying asleep, or sleeping too much",
  "Feeling tired or having little energy",
  "Poor appetite or overeating",
  "Feeling bad about yourself—or that you are a failure or have let yourself or your family down",
  "Trouble concentrating on things, such as reading the newspaper or watching television",
  "Moving or speaking so slowly that other people could have noticed? Or the opposite—being so fidgety or restless that you have been moving around a lot more than usual",
  "Thoughts that you would be better off dead or of hurting yourself in some way",
];
const BANDS = [
  { max: 4, label: "minimal" },
  { max: 9, label: "mild" },
  { max: 14, label: "moderate" },
  { max: 19, label: "moderately severe" },
  { max: 27, label: "severe" },
];

export const WRONG_PASSWORD = "wrong-password-1";
export const TAKEN_EMAIL = "taken@example.com";

export type Reply = {
  message: string;
  state: "refine" | "instrument" | "crisis" | "out_of_scope";
  choices?: string[];
};

type Options = {
  state?: "consent" | "intake" | "instrument";
  /** Answers already saved, by item id. */
  answers?: Record<string, number>;
  signedIn?: boolean;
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
  const answers = { ...options.answers };
  const requests: string[] = [];
  let result: Record<string, unknown> | null = null;
  let account: string | null = options.signedIn ? "me@example.com" : null;

  await page.context().route("**/api/**", async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    requests.push(`${method} ${pathname}`);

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
    if (pathname === `/api/sessions/${SESSION_ID}/questionnaire`) {
      return route.fulfill({
        json: {
          instrument_id: "phq9",
          version: "1.0.0",
          name: "Patient Health Questionnaire-9 (PHQ-9)",
          stem: STEM,
          items: PHQ9_ITEMS.map((text, index) => ({
            id: String(index + 1),
            text,
            options: OPTIONS,
            answer: answers[String(index + 1)] ?? null,
          })),
        },
      });
    }
    const answerMatch = pathname.match(/\/questionnaire\/items\/(\d+)$/);
    if (answerMatch && method === "PUT") {
      answers[answerMatch[1]] = request.postDataJSON().value;
      return route.fulfill({ status: 204 });
    }
    if (pathname === `/api/sessions/${SESSION_ID}/questionnaire/submit`) {
      const score = Object.values(answers).reduce((sum, value) => sum + value, 0);
      const flagged = (answers["9"] ?? 0) > 0;
      result = {
        id: RESULT_ID,
        instrument_id: "phq9",
        instrument_name: "Patient Health Questionnaire-9 (PHQ-9)",
        score,
        max_score: 27,
        band: BANDS.find(({ max }) => score <= max)?.label,
        sections: [
          { heading: "Your score", body: `PHQ-9: ${score} out of 27.` },
          { heading: "What this means", body: "Your answers fall in this range for depression symptoms." },
          { heading: "Suggested next steps", body: "Talk to a doctor if this worries you." },
          { heading: "About this result", body: "This is a screening result, not a clinical assessment." },
        ],
        safety_flags: flagged ? ["self_harm_thoughts"] : [],
        helplines: flagged ? HELPLINES : [],
        created_at: "2026-12-26T10:00:00Z",
      };
      Object.assign(session, { state: "report", result_id: RESULT_ID });
      return route.fulfill({ json: result });
    }
    if (pathname === `/api/results/${RESULT_ID}/pdf`) {
      return route.fulfill({
        body: "%PDF-1.4",
        contentType: "application/pdf",
        headers: { "content-disposition": 'attachment; filename="miraat-report.pdf"' },
      });
    }
    if (pathname === `/api/results/${RESULT_ID}`) {
      return result
        ? route.fulfill({ json: result })
        : route.fulfill({ status: 404, json: { detail: "Result not found" } });
    }
    if (pathname === `/api/me/results/${RESULT_ID}` && method === "DELETE") {
      result = null;
      return route.fulfill({ status: 204 });
    }
    if (pathname === "/api/auth/signup" || pathname === "/api/auth/login") {
      const { email, password } = request.postDataJSON();
      if (password === WRONG_PASSWORD) {
        return route.fulfill({ status: 401, json: { detail: "Email or password is incorrect" } });
      }
      if (pathname.endsWith("signup") && email === TAKEN_EMAIL) {
        return route.fulfill({ status: 409, json: { detail: "An account with this email already exists" } });
      }
      account = email;
      return route.fulfill({
        status: pathname.endsWith("signup") ? 201 : 200,
        json: { authenticated: true, email },
      });
    }
    if (pathname === "/api/auth/logout") {
      account = null;
      return route.fulfill({ status: 204 });
    }
    if (pathname.startsWith("/api/me") && !account) {
      return route.fulfill({ status: 401, json: { detail: "Sign in first" } });
    }
    if (pathname === "/api/me/results") {
      return route.fulfill({
        json: result
          ? [
              {
                id: RESULT_ID,
                instrument_id: result.instrument_id,
                instrument_version: "1.0.0",
                score: result.score,
                band: result.band,
                safety_flags: result.safety_flags,
                created_at: result.created_at,
              },
            ]
          : [],
      });
    }
    if (pathname === "/api/me" && method === "DELETE") {
      account = null;
      result = null;
      return route.fulfill({ status: 204 });
    }
    if (pathname === "/api/auth/me") {
      return route.fulfill({
        json: { authenticated: account !== null, email: account },
        headers: { "set-cookie": "miraat_csrf=test-token; Path=/" },
      });
    }
    return route.fulfill({ status: 404, json: { detail: "not mocked" } });
  });

  return { turnKeys, answers, requests };
}
