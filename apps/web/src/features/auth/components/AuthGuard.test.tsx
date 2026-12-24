import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { RequireAuth } from "@/features/auth/components/AuthGuard";
import { i18n } from "@/lib/i18n/i18n";

function renderProtectedRoutes(initialPath: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={[initialPath]}>
          <Routes>
            <Route path="/login" element={<div>LOGIN_PAGE</div>} />
            <Route path="/force-change-password" element={<div>FORCE_CHANGE_PAGE</div>} />
            <Route element={<RequireAuth requiredScope="CLINIC" />}>
              <Route path="/dashboard" element={<div>DASHBOARD_PAGE</div>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

describe("AuthGuard 路由鎖門與 E12 強制改密攔截", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  // 測試原因／保護點：防止未登入使用者直接瀏覽工作台（必導向 /login），且防止首登尚未改密者（mustChangePassword=true）繞過改密頁偷進 /dashboard（E12）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #3.4
  it("未登入導向 /login，mustChangePassword=true 強制鎖導 /force-change-password（E12）", async () => {
    // 1. /auth/me 回 401 → 導向 /login
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          code: "UNAUTHORIZED",
          messageKey: "errors.auth.unauthorized",
          details: null,
          traceId: "req_guard_01",
        }),
        { status: 401, headers: { "Content-Type": "application/json" } },
      ),
    );
    const { unmount } = renderProtectedRoutes("/dashboard");
    expect(await screen.findByText("LOGIN_PAGE")).toBeInTheDocument();
    unmount();

    // 2. /auth/me 回 mustChangePassword=true → 強制鎖導 /force-change-password
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: "00000000-0000-0000-0000-000000000010",
          accountScope: "CLINIC",
          clinicId: "00000000-0000-0000-0000-000000000001",
          clinicName: "示範診所",
          email: "owner@clinic.tw",
          displayName: "王院長",
          roles: ["CLINIC_OWNER"],
          permissions: ["AUDIT_READ_ALL"],
          mustChangePassword: true,
          preferredLocale: null,
          clinicDefaultLocale: "zh-TW",
          effectiveLocale: "zh-TW",
          hasBoundBadge: false,
          badgeDisplayHint: null,
          isUsingRescueChannel: false,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    renderProtectedRoutes("/dashboard");
    expect(await screen.findByText("FORCE_CHANGE_PAGE")).toBeInTheDocument();
  });
});
