import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LoginPage } from "@/features/auth/pages/LoginPage";
import { i18n } from "@/lib/i18n/i18n";

function renderLoginPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

describe("LoginPage 雙軌動態切換與僅卡模式折疊救援入口", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  // 測試原因／保護點：驗證診所同時開放帳密與員工卡時可切換雙軌頁籤；當僅開放員工卡登入時自動隱藏一般帳密頁籤並保留折疊 E6 救援入口。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #3.3
  it("依 login-options 動態渲染雙軌頁籤，並於僅卡模式隱藏一般帳密頁籤僅留折疊 E6 救援入口", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();

    // 1. 雙軌皆開啟：應呈現帳密與員工卡兩個頁籤
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          clinicId: "00000000-0000-0000-0000-000000000001",
          clinicName: "安康示範診所",
          defaultLocale: "zh-TW",
          allowPasswordLogin: true,
          allowBadgeLogin: true,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    const { unmount } = renderLoginPage();
    expect(await screen.findByText("安康示範診所")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "帳號密碼登入" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "員工卡刷卡登入" })).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "員工卡刷卡登入" }));
    expect(screen.getByLabelText("員工卡感應刷卡")).toBeInTheDocument();
    unmount();

    // 2. 僅員工卡登入開啟：隱藏帳密頁籤、直接顯示刷卡面板，展開後才出現緊急救援帳密登入
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          clinicId: "00000000-0000-0000-0000-000000000001",
          clinicName: "安康示範診所",
          defaultLocale: "zh-TW",
          allowPasswordLogin: false,
          allowBadgeLogin: true,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    renderLoginPage();
    expect(await screen.findByLabelText("員工卡感應刷卡")).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "帳號密碼登入" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("電子郵件")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "緊急救援帳密登入" }));
    expect(screen.getByLabelText("電子郵件")).toBeInTheDocument();
  });
});
