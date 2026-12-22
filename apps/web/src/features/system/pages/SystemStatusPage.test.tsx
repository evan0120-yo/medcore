import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { SystemStatusPage } from "@/features/system/pages/SystemStatusPage";
import { i18n } from "@/lib/i18n/i18n";
import { useLocaleStore } from "@/stores/locale-store";

function renderStatusPage() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
      },
    },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={queryClient}>
        <SystemStatusPage />
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

describe("SystemStatusPage 健康狀態渲染", () => {
  beforeEach(() => {
    useLocaleStore.getState().setLocale("zh-TW");
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  // 測試原因／保護點：驗證 GET /api/v1/health 回傳 200 ok 時，就緒頁面正確呈現環境、DB 與 Redis 正常徽章及 traceId，確保全端聯調回饋正確。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #5、§測試與驗收條件 #2（前端測試 #4）
  it("健康檢查正常時顯示 ok 與 DB / Redis 連線正常狀態", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          status: "ok",
          environment: "development",
          services: {
            database: "up",
            redis: "up",
          },
          traceId: "req_health_ok_01",
        }),
        {
          status: 200,
          headers: { "Content-Type": "application/json" },
        },
      ),
    );

    renderStatusPage();

    expect(await screen.findByText("正常運作")).toBeInTheDocument();
    expect(screen.getByText("development")).toBeInTheDocument();
    expect(screen.getAllByText("連線正常")).toHaveLength(2);
    expect(screen.getByText(/req_health_ok_01/)).toBeInTheDocument();
  });

  // 測試原因／保護點：驗證後端不可達或回傳錯誤時，就緒頁面以 i18n 錯誤訊息區塊清楚提示失敗與 traceId，避免白屏或吞錯。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #5、§測試與驗收條件 #2（前端測試 #4）
  it("健康檢查失敗時顯示對應多語系錯誤提示", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          code: "INTERNAL_SERVER_ERROR",
          messageKey: "errors.common.internalServerError",
          details: null,
          traceId: "req_health_err_01",
        }),
        {
          status: 500,
          headers: { "Content-Type": "application/json" },
        },
      ),
    );

    renderStatusPage();

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByText("無法取得系統健康狀態")).toBeInTheDocument();
    expect(screen.getByText("伺服器發生非預期錯誤，請稍後再試。")).toBeInTheDocument();
    expect(screen.getByText(/req_health_err_01/)).toBeInTheDocument();
  });
});
