import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, CSRF_HEADER_NAME, CSRF_HEADER_VALUE, httpClient } from "@/lib/api/http-client";

describe("httpClient 統一請求、CSRF Header 與錯誤契約解析", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  // 測試原因／保護點：驗證 httpClient 固定攜帶 credentials: "include"（對齊 Cookie Session），且遇後端 400 ErrorResponseDto 時正確拋出含 messageKey 與 traceId 的 ApiError 供前端翻譯。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #5、§測試與驗收條件 #2（前端測試 #3）
  it("遇 400 ErrorResponseDto 拋出強型別 ApiError 並保留 messageKey 與 traceId", async () => {
    const mockFetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          code: "VALIDATION_ERROR",
          messageKey: "errors.common.validationFailed",
          details: [{ field: "email", reason: "invalid email", type: "value_error" }],
          traceId: "req_err_test_001",
        }),
        {
          status: 400,
          headers: {
            "Content-Type": "application/json",
            "X-Trace-Id": "req_err_test_001",
          },
        },
      ),
    );

    let caughtError: unknown = null;
    try {
      await httpClient("/api/v1/demo", { method: "POST", body: { email: "bad" } });
    } catch (error) {
      caughtError = error;
    }

    expect(mockFetch).toHaveBeenCalledWith(
      "/api/v1/demo",
      expect.objectContaining({
        method: "POST",
        credentials: "include",
      }),
    );

    expect(caughtError).toBeInstanceOf(ApiError);
    const apiError = caughtError as ApiError;
    expect(apiError.status).toBe(400);
    expect(apiError.code).toBe("VALIDATION_ERROR");
    expect(apiError.messageKey).toBe("errors.common.validationFailed");
    expect(apiError.traceId).toBe("req_err_test_001");
    expect(apiError.details).toEqual([
      { field: "email", reason: "invalid email", type: "value_error" },
    ]);
  });

  // 測試原因／保護點：確保 POST / PATCH 等非安全寫入請求自動附帶 X-Requested-With: MedHub 通過後端 CsrfHeaderMiddleware，而安全 GET 請求不強制附加。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §架構與模組設計 #5、§測試與驗收條件 #3.2
  it("寫入請求（POST/PATCH）自動附帶 CSRF 自訂 Header，GET 請求不強制附加", async () => {
    const mockFetch = vi.spyOn(globalThis, "fetch").mockImplementation(
      async () =>
        new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
    );

    await httpClient("/api/v1/auth/login-options");
    await httpClient("/api/v1/auth/logout", { method: "POST" });
    await httpClient("/api/v1/me/locale", { method: "PATCH", body: { locale: "en" } });

    const getHeaders = mockFetch.mock.calls[0]?.[1]?.headers as Headers;
    const postHeaders = mockFetch.mock.calls[1]?.[1]?.headers as Headers;
    const patchHeaders = mockFetch.mock.calls[2]?.[1]?.headers as Headers;

    expect(getHeaders.get(CSRF_HEADER_NAME)).toBeNull();
    expect(postHeaders.get(CSRF_HEADER_NAME)).toBe(CSRF_HEADER_VALUE);
    expect(patchHeaders.get(CSRF_HEADER_NAME)).toBe(CSRF_HEADER_VALUE);
  });
});
