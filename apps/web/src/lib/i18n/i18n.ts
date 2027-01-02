import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import enAudit from "@/locales/en/audit.json";
import enAuth from "@/locales/en/auth.json";
import enClinic from "@/locales/en/clinic.json";
import enCommon from "@/locales/en/common.json";
import enPatients from "@/locales/en/patients.json";
import enPlatform from "@/locales/en/platform.json";
import enRegistrations from "@/locales/en/registrations.json";
import enSchedule from "@/locales/en/schedule.json";
import enStaff from "@/locales/en/staff.json";
import zhCNAudit from "@/locales/zh-CN/audit.json";
import zhCNAuth from "@/locales/zh-CN/auth.json";
import zhCNClinic from "@/locales/zh-CN/clinic.json";
import zhCNCommon from "@/locales/zh-CN/common.json";
import zhCNPatients from "@/locales/zh-CN/patients.json";
import zhCNPlatform from "@/locales/zh-CN/platform.json";
import zhCNRegistrations from "@/locales/zh-CN/registrations.json";
import zhCNSchedule from "@/locales/zh-CN/schedule.json";
import zhCNStaff from "@/locales/zh-CN/staff.json";
import zhTWAudit from "@/locales/zh-TW/audit.json";
import zhTWAuth from "@/locales/zh-TW/auth.json";
import zhTWClinic from "@/locales/zh-TW/clinic.json";
import zhTWCommon from "@/locales/zh-TW/common.json";
import zhTWPatients from "@/locales/zh-TW/patients.json";
import zhTWPlatform from "@/locales/zh-TW/platform.json";
import zhTWRegistrations from "@/locales/zh-TW/registrations.json";
import zhTWSchedule from "@/locales/zh-TW/schedule.json";
import zhTWStaff from "@/locales/zh-TW/staff.json";

export const SUPPORTED_LOCALES = ["en", "zh-TW", "zh-CN"] as const;
export type SupportedLocale = (typeof SUPPORTED_LOCALES)[number];
export const DEFAULT_LOCALE: SupportedLocale = "zh-TW";

// 按模組 namespace 註冊三語系資源，並由 locales.test.ts 鎖定鍵值 100% 齊備（對齊 01_01/D-19、01_02/D-18、01_03、02_01、02_02、02_03）
export const i18nResources = {
  en: {
    common: enCommon,
    auth: enAuth,
    platform: enPlatform,
    audit: enAudit,
    clinic: enClinic,
    staff: enStaff,
    patients: enPatients,
    schedule: enSchedule,
    registrations: enRegistrations,
  },
  "zh-TW": {
    common: zhTWCommon,
    auth: zhTWAuth,
    platform: zhTWPlatform,
    audit: zhTWAudit,
    clinic: zhTWClinic,
    staff: zhTWStaff,
    patients: zhTWPatients,
    schedule: zhTWSchedule,
    registrations: zhTWRegistrations,
  },
  "zh-CN": {
    common: zhCNCommon,
    auth: zhCNAuth,
    platform: zhCNPlatform,
    audit: zhCNAudit,
    clinic: zhCNClinic,
    staff: zhCNStaff,
    patients: zhCNPatients,
    schedule: zhCNSchedule,
    registrations: zhCNRegistrations,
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
    ns: [
      "common",
      "auth",
      "platform",
      "audit",
      "clinic",
      "staff",
      "patients",
      "schedule",
      "registrations",
    ],
    interpolation: {
      escapeValue: false,
    },
  });
}

export { i18n };
