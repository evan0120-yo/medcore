import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import enAudit from "@/locales/en/audit.json";
import enAuth from "@/locales/en/auth.json";
import enCommon from "@/locales/en/common.json";
import enPlatform from "@/locales/en/platform.json";
import zhCNAudit from "@/locales/zh-CN/audit.json";
import zhCNAuth from "@/locales/zh-CN/auth.json";
import zhCNCommon from "@/locales/zh-CN/common.json";
import zhCNPlatform from "@/locales/zh-CN/platform.json";
import zhTWAudit from "@/locales/zh-TW/audit.json";
import zhTWAuth from "@/locales/zh-TW/auth.json";
import zhTWCommon from "@/locales/zh-TW/common.json";
import zhTWPlatform from "@/locales/zh-TW/platform.json";

export const SUPPORTED_LOCALES = ["en", "zh-TW", "zh-CN"] as const;
export type SupportedLocale = (typeof SUPPORTED_LOCALES)[number];
export const DEFAULT_LOCALE: SupportedLocale = "zh-TW";

// 按模組 namespace 註冊三語系資源，並由 locales.test.ts 鎖定鍵值 100% 齊備（對齊 01_01/D-19、01_02/D-18）
export const i18nResources = {
  en: {
    common: enCommon,
    auth: enAuth,
    platform: enPlatform,
    audit: enAudit,
  },
  "zh-TW": {
    common: zhTWCommon,
    auth: zhTWAuth,
    platform: zhTWPlatform,
    audit: zhTWAudit,
  },
  "zh-CN": {
    common: zhCNCommon,
    auth: zhCNAuth,
    platform: zhCNPlatform,
    audit: zhCNAudit,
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
    ns: ["common", "auth", "platform", "audit"],
    interpolation: {
      escapeValue: false,
    },
  });
}

export { i18n };
