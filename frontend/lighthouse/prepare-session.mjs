// Finishes a check-in against the running stack and saves the session cookie,
// so Lighthouse can open the check-in and result pages as that person.
import { mkdirSync, writeFileSync } from "node:fs";
import { randomUUID } from "node:crypto";

const ORIGIN = process.env.LIGHTHOUSE_ORIGIN ?? "http://localhost:3100";
const OUTPUT = ".lighthouseci/cookie.json";
const MESSAGE = "I feel sad, hopeless and empty. I have no interest in anything.";
const MAX_TURNS = 8;

const cookies = new Map();

function remember(response) {
  for (const header of response.headers.getSetCookie()) {
    const [pair] = header.split(";");
    const [name, ...value] = pair.split("=");
    cookies.set(name, value.join("="));
  }
}

async function call(method, path, { body, headers = {} } = {}) {
  const response = await fetch(`${ORIGIN}/api${path}`, {
    method,
    headers: {
      cookie: [...cookies].map(([name, value]) => `${name}=${value}`).join("; "),
      "x-csrf-token": cookies.get("miraat_csrf") ?? "",
      ...(body ? { "content-type": "application/json" } : {}),
      ...headers,
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  remember(response);
  if (!response.ok) {
    throw new Error(`${method} ${path} answered ${response.status}`);
  }
  return response.status === 204 ? null : response.json();
}

const session = await call("GET", "/sessions/current");
await call("POST", `/sessions/${session.id}/consent`);

let state = "intake";
for (let turn = 0; turn < MAX_TURNS && state !== "instrument"; turn++) {
  ({ state } = await call("POST", `/sessions/${session.id}/turns`, {
    body: { text: MESSAGE },
    headers: { "idempotency-key": randomUUID() },
  }));
}
if (state !== "instrument") {
  throw new Error(`The check-in ended in the ${state} state`);
}

const { items } = await call("GET", `/sessions/${session.id}/questionnaire`);
for (const item of items) {
  await call("PUT", `/sessions/${session.id}/questionnaire/items/${item.id}`, {
    body: { value: item.options[0].score },
  });
}
await call("POST", `/sessions/${session.id}/questionnaire/submit`);

mkdirSync(".lighthouseci", { recursive: true });
writeFileSync(OUTPUT, JSON.stringify({ cookie: `miraat_session=${cookies.get("miraat_session")}` }));
