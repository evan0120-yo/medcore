import { Search, X } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export interface PatientQuickSearchBarProps {
  value: string;
  onChange: (value: string) => void;
  onClear?: () => void;
  isLoading?: boolean;
  autoFocus?: boolean;
}

/** 共用病人五條件即時模糊快查列（姓名、電話、證件號碼、生日、病歷號），供 /patients 與未來 02_03 掛號頁直接複用。 */
export function PatientQuickSearchBar({
  value,
  onChange,
  onClear,
  isLoading = false,
  autoFocus = false,
}: PatientQuickSearchBarProps) {
  const { t } = useTranslation("patients");

  const handleClear = () => {
    if (onClear) {
      onClear();
    } else {
      onChange("");
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="relative flex-1 min-w-[240px]">
        <Search
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
          aria-hidden="true"
        />
        <Input
          type="search"
          aria-label={t("search.label")}
          placeholder={t("search.placeholder")}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          autoFocus={autoFocus}
          className="pl-9 pr-16"
        />
        {isLoading && (
          <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-xs text-muted-foreground">
            {t("search.searching")}
          </span>
        )}
      </div>
      {value.trim().length > 0 && (
        <Button type="button" variant="outline" size="sm" onClick={handleClear}>
          <X className="h-3.5 w-3.5" aria-hidden="true" />
          {t("search.clear")}
        </Button>
      )}
    </div>
  );
}
