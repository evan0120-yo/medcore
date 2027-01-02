import { describe, expect, it } from "vitest";

import { i18nResources, SUPPORTED_LOCALES } from "@/lib/i18n/i18n";

function collectLeafKeys(obj: Record<string, unknown>, prefix = ""): string[] {
  const keys: string[] = [];
  for (const [key, value] of Object.entries(obj)) {
    const fullKey = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "object" && value !== null && !Array.isArray(value)) {
      keys.push(...collectLeafKeys(value as Record<string, unknown>, fullKey));
    } else {
      keys.push(fullKey);
    }
  }
  return keys.sort();
}

describe("三語系鍵值完整對齊驗證", () => {
  // 測試原因／保護點：防止 en / zh-TW / zh-CN 各模組 namespace（common/auth/platform/audit/clinic/staff/patients/schedule/registrations）語系檔發生漏翻或鍵值結構漂移，確保三語系切換零缺字。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-07
  it("所有支援語系之各 namespace（common/auth/platform/audit/clinic/staff/patients/schedule/registrations）鍵值集合必須 100% 一致", () => {
    const baseLocale = SUPPORTED_LOCALES[0];
    const baseNamespaces = Object.keys(i18nResources[baseLocale]).sort();

    expect(baseNamespaces).toEqual([
      "audit",
      "auth",
      "clinic",
      "common",
      "patients",
      "platform",
      "registrations",
      "schedule",
      "staff",
    ]);

    for (const locale of SUPPORTED_LOCALES) {
      const currentNamespaces = Object.keys(i18nResources[locale]).sort();
      expect(currentNamespaces).toEqual(baseNamespaces);

      for (const ns of baseNamespaces) {
        const baseDict = i18nResources[baseLocale][
          ns as keyof (typeof i18nResources)[typeof baseLocale]
        ] as Record<string, unknown>;
        const targetDict = i18nResources[locale][
          ns as keyof (typeof i18nResources)[typeof locale]
        ] as Record<string, unknown>;
        expect(collectLeafKeys(targetDict)).toEqual(collectLeafKeys(baseDict));
      }
    }
  });
});
