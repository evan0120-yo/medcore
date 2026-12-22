import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import enCommon from "@/locales/en/common.json";
import zhCNCommon from "@/locales/zh-CN/common.json";
import zhTWCommon from "@/locales/zh-TW/common.json";

export const SUPPORTED_LOCALES = ["en", "zh-TW", "zh-CN"] as const;
export type SupportedLocale = (typeof SUPPORTED_LOCALES)[number];
export const DEFAULT_LOCALE: SupportedLocale = "zh-TW";

// 按模組 namespace 註冊三語系資源，未來擴充第四語系或新模組（如 auth.json）僅需於此註冊（對齊 D-19）
export const i18nResources = {
  en: {
    common: enCommon,
  },
  "zh-TW": {
    common: zhTWCommon,
  },
  "zh-CN": {
    common: zhCNCommon,
  },
} as const;

export function isSupportedLocale(value: unknown): value is SupportedLocale {
  return typeof value === "string" && (SUPPORTED_LOCALES as readonly string[]).includes(value);
}

if (!i18n.isInitialized) {
  void i18n.use(initReactI18next).init({
    resources: i18nResources,
    lng: DEFAULT_LOCALE,
    fallbackLng: DEFAULT_LOCALE,
    defaultNS: "common",
    ns: ["common"],
    interpolation: {
      escapeValue: false,
    },
  });
}

export { i18n };
