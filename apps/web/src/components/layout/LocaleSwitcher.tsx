import { Globe } from "lucide-react";
import type { ChangeEvent } from "react";
import { useTranslation } from "react-i18next";

import { Select } from "@/components/ui/select";
import { isSupportedLocale, SUPPORTED_LOCALES } from "@/lib/i18n/i18n";
import { useLocaleStore } from "@/stores/locale-store";

export function LocaleSwitcher() {
  const { t } = useTranslation("common");
  const locale = useLocaleStore((state) => state.locale);
  const setLocale = useLocaleStore((state) => state.setLocale);

  const handleChange = (event: ChangeEvent<HTMLSelectElement>) => {
    const nextValue = event.target.value;
    if (isSupportedLocale(nextValue)) {
      setLocale(nextValue);
    }
  };

  return (
    <label className="inline-flex items-center gap-2 text-sm text-muted-foreground">
      <Globe className="h-4 w-4 text-primary" aria-hidden="true" />
      <span className="sr-only">{t("locale.label")}</span>
      <Select
        aria-label={t("locale.label")}
        value={locale}
        onChange={handleChange}
        data-testid="locale-switcher"
      >
        {SUPPORTED_LOCALES.map((code) => (
          <option key={code} value={code}>
            {t(`locale.options.${code}`)}
          </option>
        ))}
      </Select>
    </label>
  );
}
