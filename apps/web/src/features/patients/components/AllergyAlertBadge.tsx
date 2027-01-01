import { AlertTriangle, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { AllergyStatus } from "@/lib/api/generated/types.gen";

export interface AllergyAlertBadgeProps {
  patientId: string;
  hasClinicalAlert: boolean;
  allergyStatus: AllergyStatus;
  canViewAllergies: boolean;
  onOpenDrawer: (patientId: string) => void;
  size?: "sm" | "md";
}

/**
 * 共用防窺 ⚠️ 臨床過敏／重大註記警示鈕（供 /patients、/patients/:id 與未來 02_03/02_04 掛號候診列複用）。
 * 嚴格防窺（TC-023）：本元件絕不呈現任何過敏藥物名稱或懷孕等敏感明文；須具權限且主動點擊始展開 AllergyDrawer。
 */
export function AllergyAlertBadge({
  patientId,
  hasClinicalAlert,
  allergyStatus,
  canViewAllergies,
  onOpenDrawer,
  size = "sm",
}: AllergyAlertBadgeProps) {
  const { t } = useTranslation("patients");
  const [showNoPermissionNotice, setShowNoPermissionNotice] = useState(false);

  const handleClick = () => {
    if (canViewAllergies) {
      setShowNoPermissionNotice(false);
      onOpenDrawer(patientId);
      return;
    }
    setShowNoPermissionNotice((prev) => !prev);
  };

  const sizeClass = size === "md" ? "px-3 py-1.5 text-xs" : "px-2 py-1 text-xs";

  const visualClass = hasClinicalAlert
    ? "border-amber-400 bg-amber-100 text-amber-950 hover:bg-amber-200 font-semibold"
    : allergyStatus === "NKDA"
      ? "border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
      : "border-border bg-secondary/60 text-muted-foreground hover:bg-secondary";

  const label = hasClinicalAlert
    ? t("allergy.badgeAlertLabel")
    : allergyStatus === "NKDA"
      ? t("allergy.badgeStatusNkda")
      : t("allergy.badgeStatusNotAssessed");

  return (
    <div className="inline-flex flex-col items-start gap-1">
      <button
        type="button"
        data-testid={`allergy-badge-${patientId}`}
        title={canViewAllergies ? t("allergy.badgeAlertTitle") : t("allergy.badgeNoPermissionHint")}
        aria-label={
          hasClinicalAlert ? t("allergy.badgeAlertTitle") : `${label} (${t("allergy.drawerTitle")})`
        }
        onClick={handleClick}
        className={`inline-flex items-center gap-1.5 rounded-full border transition-colors ${sizeClass} ${visualClass}`}
      >
        {hasClinicalAlert ? (
          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-700" aria-hidden="true" />
        ) : (
          <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        )}
        <span>{label}</span>
      </button>
      {showNoPermissionNotice && !canViewAllergies && (
        <span role="status" className="text-[11px] text-amber-800">
          {t("allergy.badgeNoPermissionHint")}
        </span>
      )}
    </div>
  );
}
