import type { paths } from "./schema";

const CSRF_COOKIE = "miraat_csrf";
const CSRF_HEADER = "X-CSRF-Token";
const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export type ApiPath = Extract<keyof paths, `/api/${string}`>;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ApiOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  /** Values for the `{name}` parts of the path. */
  params?: Record<string, string>;
  body?: unknown;
  headers?: Record<string, string>;
};

function readCookie(name: string): string | undefined {
  const prefix = `${name}=`;
  const cookie = document.cookie.split("; ").find((part) => part.startsWith(prefix));
  return cookie?.slice(prefix.length);
}

function fillPath(path: ApiPath, params: Record<string, string>): string {
  return path.replace(/\{(\w+)\}/g, (_, name: string) => {
    const value = params[name];
    if (value === undefined) {
      throw new Error(`missing path parameter: ${name}`);
    }
    return encodeURIComponent(value);
  });
}

async function errorMessage(response: Response): Promise<string> {
  const data: unknown = await response.json().catch(() => null);
  if (data && typeof data === "object" && "detail" in data && typeof data.detail === "string") {
    return data.detail;
  }
  return "Something went wrong. Try again.";
}

export async function apiFetch<T = void>(path: ApiPath, options: ApiOptions = {}): Promise<T> {
  const { method = "GET", params = {}, body, headers = {} } = options;
  const requestHeaders = new Headers(headers);

  if (body !== undefined) {
    requestHeaders.set("Content-Type", "application/json");
  }
  const token = readCookie(CSRF_COOKIE);
  if (token && UNSAFE_METHODS.has(method)) {
    requestHeaders.set(CSRF_HEADER, token);
  }

  const response = await fetch(fillPath(path, params), {
    method,
    headers: requestHeaders,
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: "same-origin",
  });

  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response));
  }
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T);
}
