import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { ApiError, apiFetch } from "./client";

const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("document", { cookie: "other=1; miraat_csrf=token-123" });
  fetchMock.mockResolvedValue(Response.json({}));
});

afterEach(() => {
  vi.unstubAllGlobals();
  fetchMock.mockReset();
});

function sentHeaders(): Headers {
  return new Headers(fetchMock.mock.calls[0][1]?.headers);
}

test("a POST carries the CSRF header", async () => {
  await apiFetch("/api/sessions", { method: "POST" });

  expect(sentHeaders().get("X-CSRF-Token")).toBe("token-123");
});

test("a first POST gets the CSRF cookie before it is sent", async () => {
  const cookies = { cookie: "" };
  vi.stubGlobal("document", cookies);
  fetchMock.mockImplementation(async (url) => {
    if (url === "/api/auth/me") {
      cookies.cookie = "miraat_csrf=fresh-token";
    }
    return Response.json({});
  });

  await apiFetch("/api/sessions", { method: "POST" });

  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["/api/auth/me", "/api/sessions"]);
  expect(new Headers(fetchMock.mock.calls[1][1]?.headers).get("X-CSRF-Token")).toBe("fresh-token");
});

test("a GET does not carry the CSRF header", async () => {
  await apiFetch("/api/sessions/current");

  expect(sentHeaders().has("X-CSRF-Token")).toBe(false);
});

test("path parameters are filled and encoded", async () => {
  await apiFetch("/api/results/{result_id}", { params: { result_id: "a/b" } });

  expect(fetchMock.mock.calls[0][0]).toBe("/api/results/a%2Fb");
});

test("an error response throws with the server's message", async () => {
  fetchMock.mockResolvedValue(Response.json({ detail: "Session expired" }, { status: 404 }));

  await expect(apiFetch("/api/sessions/current")).rejects.toEqual(
    new ApiError(404, "Session expired"),
  );
});
