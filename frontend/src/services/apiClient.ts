import { useAuthStore } from "../app/authStore";

const API_BASE = "/api/v1";

export class ApiError extends Error {
  status: number;
  errorCode: string;
  detail: string;

  constructor(status: number, errorCode: string, detail: string) {
    super(detail);
    this.status = status;
    this.errorCode = errorCode;
    this.detail = detail;
  }
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    return new ApiError(
      res.status,
      body.error_code ?? "API_ERROR",
      body.detail ?? res.statusText
    );
  } catch {
    return new ApiError(res.status, "HTTP_ERROR", res.statusText);
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const { accessToken, activeCompanyId, refreshTokens, logout } = useAuthStore.getState();

  const buildHeaders = (token: string | null): HeadersInit => ({
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(activeCompanyId ? { "X-Company-ID": activeCompanyId } : {}),
    ...(options.headers ?? {}),
  });

  let res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: buildHeaders(accessToken),
  });

  if (res.status === 401 && accessToken && !path.startsWith("/iam/auth/")) {
    const renewed = await refreshTokens();
    if (renewed) {
      const nextToken = useAuthStore.getState().accessToken;
      res = await fetch(`${API_BASE}${path}`, {
        ...options,
        headers: buildHeaders(nextToken),
      });
    } else {
      logout();
    }
  }

  if (!res.ok) {
    throw await parseError(res);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export const api = {
  get: <T>(path: string) => apiRequest<T>(path, { method: "GET" }),
  post: <T>(path: string, body?: unknown) =>
    apiRequest<T>(path, {
      method: "POST",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  patch: <T>(path: string, body?: unknown) =>
    apiRequest<T>(path, {
      method: "PATCH",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  put: <T>(path: string, body?: unknown) =>
    apiRequest<T>(path, {
      method: "PUT",
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  delete: <T>(path: string) => apiRequest<T>(path, { method: "DELETE" }),
};
