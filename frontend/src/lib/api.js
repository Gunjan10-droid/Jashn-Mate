const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();

const statusTypes = {
  400: "validation",
  401: "authentication",
  403: "authorization",
  422: "validation",
};

export class ApiError extends Error {
  constructor(kind, message, { status, code, requestId, details, cause } = {}) {
    super(message, { cause });
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }
}

export const apiConfigured = Boolean(baseUrl);

export const apiGet = (path, options) => apiRequest(path, options);

export async function apiRequest(path, {
  method = "GET", body, signal, accessToken, headers, timeoutMs = 8000,
} = {}) {
  if (!apiConfigured) {
    throw new ApiError("unavailable", "The API is not configured.");
  }

  let url;
  try {
    url = new URL(baseUrl.replace(/\/+$/, "") + "/" + path.replace(/^\/+/, ""));
    if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) {
      throw new Error("Expected a public HTTP(S) API URL.");
    }
    if (accessToken && url.protocol !== "https:"
      && !(process.env.NODE_ENV === "development" && ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname))) {
      throw new Error("A secure API base URL is required for authenticated requests.");
    }
  } catch (cause) {
    throw new ApiError("unavailable", "The API address is invalid.", { cause });
  }

  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), timeoutMs);
  const requestSignal = signal ? AbortSignal.any([signal, timeout.signal]) : timeout.signal;

  try {
    const response = await fetch(url, {
      method,
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      headers: {
        Accept: "application/json",
        ...headers,
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(accessToken ? { Authorization: "Bearer " + accessToken } : {}),
      },
      signal: requestSignal,
    });
    const responseText = await response.text();
    let payload;
    try {
      payload = responseText ? JSON.parse(responseText) : null;
    } catch (cause) {
      if (response.ok) {
        throw new ApiError("response", "The API returned invalid JSON.", { cause });
      }
    }

    if (!response.ok) {
      const status = response.status;
      throw new ApiError(
        statusTypes[status] ?? (status >= 500 ? "server" : "request"),
        typeof payload?.error?.message === "string" ? payload.error.message : "The API request failed.",
        {
          status,
          code: payload?.error?.code,
          details: payload?.error?.details,
          requestId: payload?.error?.requestId ?? response.headers.get("x-request-id"),
        },
      );
    }
    return payload;
  } catch (error) {
    if (signal?.aborted) throw signal.reason;
    if (timeout.signal.aborted) {
      throw new ApiError("timeout", "The API request timed out.", { cause: error });
    }
    if (error instanceof ApiError) throw error;
    throw new ApiError("network", "The API could not be reached.", { cause: error });
  } finally {
    clearTimeout(timer);
  }
}

export function isRetryable(error) {
  return error?.kind === "network" || error?.kind === "timeout"
    || [500, 502, 503, 504].includes(error?.status);
}
