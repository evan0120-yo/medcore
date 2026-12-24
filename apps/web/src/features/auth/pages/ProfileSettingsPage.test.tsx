import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProfileSettingsPage } from "@/features/auth/pages/ProfileSettingsPage";
import { i18n } from "@/lib/i18n/i18n";

describe("ProfileSettingsPage 綁卡末 4 碼提示、改密驗證與個人語系切換", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  // 測試原因／保護點：驗證個人設定頁僅顯示綁卡末 4 碼（不露原卡號）、兩次新密碼不一致時先於前端提示阻擋，且切換語系觸發 PATCH /api/v1/me/locale 落庫。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #3.5
  it("顯示末 4 碼綁卡提示、驗證改密一致並於語系切換時呼叫 PATCH /api/v1/me/locale", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();

    const mockFetch = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "00000000-0000-0000-0000-000000000010",
            accountScope: "CLINIC",
            clinicId: "00000000-0000-0000-0000-000000000001",
            clinicName: "示範診所",
            email: "owner@clinic.tw",
            displayName: "王院長",
            roles: ["CLINIC_OWNER"],
            permissions: ["AUDIT_READ_ALL"],
            mustChangePassword: false,
            preferredLocale: "zh-TW",
            clinicDefaultLocale: "zh-TW",
            effectiveLocale: "zh-TW",
            hasBoundBadge: true,
            badgeDisplayHint: "****1234",
            isUsingRescueChannel: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/me/locale")) {
        return new Response(JSON.stringify({ preferredLocale: "en", effectiveLocale: "en" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <I18nextProvider i18n={i18n}>
        <QueryClientProvider client={queryClient}>
          <MemoryRouter>
            <ProfileSettingsPage />
          </MemoryRouter>
        </QueryClientProvider>
      </I18nextProvider>,
    );

    // 1. 顯示末 4 碼綁卡提示
    expect(await screen.findByText("已綁定（****1234）")).toBeInTheDocument();

    // 2. 兩次新密碼不一致時顯示前端提示
    await user.type(screen.getByLabelText("目前密碼"), "OldPass123!");
    await user.type(screen.getByLabelText("新密碼（至少 8 碼）"), "NewPass123!");
    await user.type(screen.getByLabelText("確認新密碼"), "DifferentPass!");
    await user.click(screen.getByRole("button", { name: "更新密碼" }));
    expect(screen.getByRole("alert")).toHaveTextContent("兩次輸入的新密碼不一致。");

    // 3. 切換個人語系觸發 PATCH /api/v1/me/locale
    await user.selectOptions(screen.getByLabelText("個人介面語系偏好"), "en");
    expect(
      mockFetch.mock.calls.some(
        ([url, init]) =>
          String(url).includes("/api/v1/me/locale") &&
          init?.method === "PATCH" &&
          String(init?.body).includes('"locale":"en"'),
      ),
    ).toBe(true);
  });
});
