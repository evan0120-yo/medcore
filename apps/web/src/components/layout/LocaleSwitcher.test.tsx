import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider, useTranslation } from "react-i18next";
import { beforeEach, describe, expect, it } from "vitest";

import { LocaleSwitcher } from "@/components/layout/LocaleSwitcher";
import { i18n } from "@/lib/i18n/i18n";
import { LOCALE_STORAGE_KEY, useLocaleStore } from "@/stores/locale-store";

function LocaleProbe() {
  const { t } = useTranslation("common");
  return (
    <div>
      <LocaleSwitcher />
      <p data-testid="probe-title">{t("systemStatus.title")}</p>
    </div>
  );
}

describe("LocaleSwitcher 語系切換與持久化", () => {
  beforeEach(() => {
    window.localStorage.clear();
    useLocaleStore.getState().setLocale("zh-TW");
  });

  // 測試原因／保護點：驗證點擊 LocaleSwitcher 切換 en / zh-TW / zh-CN 時畫面文案即時重繪且同步寫入 Zustand localStorage 持久化 Store，防語系切換失靈或重整遺失。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #5、§測試與驗收條件 #2（前端測試 #2）
  it("切換 en / zh-CN / zh-TW 時畫面即時更新並寫入 localStorage", async () => {
    const user = userEvent.setup();

    render(
      <I18nextProvider i18n={i18n}>
        <LocaleProbe />
      </I18nextProvider>,
    );

    const switcher = screen.getByTestId("locale-switcher");
    expect(screen.getByTestId("probe-title")).toHaveTextContent("系統就緒狀態");

    await user.selectOptions(switcher, "en");
    expect(screen.getByTestId("probe-title")).toHaveTextContent("System Readiness");
    expect(useLocaleStore.getState().locale).toBe("en");
    expect(window.localStorage.getItem(LOCALE_STORAGE_KEY)).toContain('"locale":"en"');

    await user.selectOptions(switcher, "zh-CN");
    expect(screen.getByTestId("probe-title")).toHaveTextContent("系统就绪状态");
    expect(useLocaleStore.getState().locale).toBe("zh-CN");
    expect(window.localStorage.getItem(LOCALE_STORAGE_KEY)).toContain('"locale":"zh-CN"');
  });
});
