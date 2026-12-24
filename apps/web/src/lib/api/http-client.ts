export interface ApiValidationErrorItem {
  field: string;
  reason: string;
  type: string;
}

export interface ApiErrorPayload {
  code: string;
  messageKey: string;
  details: ApiValidationErrorItem[] | Record<string, unknown> | null;
  traceId: string;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly messageKey: string;
  readonly details: ApiValidationErrorItem[] | Record<string, unknown> | null;
  readonly traceId: string;

  constructor(params: {
    status: number;
    code: string;
    messageKey: string;
    details?: ApiValidationErrorItem[] | Record<string, unknown> | null;
    traceId?: string;
  }) {
    super(params.messageKey);
    this.name = "ApiError";
    this.status = params.status;
    this.code = params.code;
    this.messageKey = params.messageKey;
    this.details = params.details ?? null;
    this.traceId = params.traceId ?? "";
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseErrorPayload(raw: unknown, fallbackTraceId: string): ApiErrorPayload {
  if (isRecord(raw) && typeof raw.code === "string" && typeof raw.messageKey === "string") {
    const rawDetails = raw.details;
    const details =
      Array.isArray(rawDetails) || isRecord(rawDetails)
        ? (rawDetails as ApiValidationErrorItem[] | Record<string, unknown>)
        : null;
    return {
      code: raw.code,
      messageKey: raw.messageKey,
      details,
      traceId: typeof raw.traceId === "string" ? raw.traceId : fallbackTraceId,
    };
  }
  return {
    code: "INTERNAL_SERVER_ERROR",
    messageKey: "errors.common.unknown",
    details: null,
    traceId: fallbackTraceId,
  };
}

export interface HttpRequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  /** 允許特定非 2xx 狀態碼仍視為有效回應並解析 JSON（例如 /api/v1/health 之 503 degraded） */
  acceptedStatuses?: number[];
}

const SAFE_HTTP_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
export const CSRF_HEADER_NAME = "X-Requested-With";
export const CSRF_HEADER_VALUE = "MedHub";

/** 統一前端 HTTP Client：預載 credentials: "include"、寫入請求自動帶 CSRF Header 並解析 ApiError（對齊 D-04、01_01/D-18）。 */
export async function httpClient<TResponse>(
  path: string,
  options: HttpRequestOptions = {},
): Promise<TResponse> {
  const { body, headers, acceptedStatuses = [], ...rest } = options;

  const method = (rest.method ?? "GET").toUpperCase();
  const requestHeaders = new Headers(headers);
  requestHeaders.set("Accept", "application/json");
  if (!SAFE_HTTP_METHODS.has(method) && !requestHeaders.has(CSRF_HEADER_NAME)) {
    requestHeaders.set(CSRF_HEADER_NAME, CSRF_HEADER_VALUE);
  }
  if (body !== undefined && !requestHeaders.has("Content-Type")) {
    requestHeaders.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(path, {
      ...rest,
      // 預先開啟 Cookie 攜帶，無痛對齊 01_02 HttpOnly Cookie Session（對齊 D-18）
      credentials: "include",
      headers: requestHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError({
      status: 0,
      code: "NETWORK_ERROR",
      messageKey: "errors.common.networkError",
    });
  }

  const headerTraceId = response.headers.get("x-trace-id") ?? "";
  let parsedBody: unknown = null;
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    try {
      parsedBody = await response.json();
    } catch {
      parsedBody = null;
    }
  }

  if (response.ok || acceptedStatuses.includes(response.status)) {
    return parsedBody as TResponse;
  }

  const errorPayload = parseErrorPayload(parsedBody, headerTraceId);
  throw new ApiError({
    status: response.status,
    code: errorPayload.code,
    messageKey: errorPayload.messageKey,
    details: errorPayload.details,
    traceId: errorPayload.traceId,
  });
}
