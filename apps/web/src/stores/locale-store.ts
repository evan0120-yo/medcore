import { create } from "zustand";
import { persist } from "zustand/middleware";

import { DEFAULT_LOCALE, i18n, isSupportedLocale, type SupportedLocale } from "@/lib/i18n/i18n";

interface LocaleState {
  locale: SupportedLocale;
  setLocale: (locale: SupportedLocale) => void;
}

function applyLocaleSideEffects(locale: SupportedLocale): void {
  if (i18n.language !== locale) {
    void i18n.changeLanguage(locale);
  }
  if (typeof document !== "undefined") {
    document.documentElement.lang = locale;
  }
}

export const LOCALE_STORAGE_KEY = "medhub-locale";

export const useLocaleStore = create<LocaleState>()(
  persist(
    (set) => ({
      locale: DEFAULT_LOCALE,
      setLocale: (locale: SupportedLocale) => {
        applyLocaleSideEffects(locale);
        set({ locale });
      },
    }),
    {
      name: LOCALE_STORAGE_KEY,
      onRehydrateStorage: () => (state) => {
        const nextLocale = state && isSupportedLocale(state.locale) ? state.locale : DEFAULT_LOCALE;
        applyLocaleSideEffects(nextLocale);
      },
    },
  ),
);
