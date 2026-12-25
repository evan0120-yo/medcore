import { Building2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useCurrentUser } from "@/features/auth/hooks/use-auth";
import { ClinicProfileForm } from "@/features/clinic/components/ClinicProfileForm";
import { FieldSettingsEditor } from "@/features/clinic/components/FieldSettingsEditor";
import { SecurityPoliciesPanel } from "@/features/clinic/components/SecurityPoliciesPanel";

type ClinicSettingsTab = "profile" | "fieldSettings" | "policies";

export function ClinicSettingsPage() {
  const { t } = useTranslation("clinic");
  const { data: user } = useCurrentUser();
  const [activeTab, setActiveTab] = useState<ClinicSettingsTab>("profile");

  if (!user) {
    return null;
  }

  const canManageProfile = user.permissions.includes("CLINIC_PROFILE_MANAGE");
  const canManagePolicies = user.permissions.includes("CLINIC_POLICY_MANAGE");

  const effectiveTab: ClinicSettingsTab =
    activeTab === "fieldSettings" && !canManageProfile
      ? "profile"
      : activeTab === "policies" && !canManagePolicies
        ? "profile"
        : activeTab;

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2">
          <Building2 className="h-6 w-6 text-primary" aria-hidden="true" />
          <h1 className="text-2xl font-semibold tracking-tight">{t("page.title")}</h1>
        </div>
        <p className="mt-1 text-sm text-muted-foreground">{t("page.subtitle")}</p>
      </div>

      {/* 分頁切換（依語意化權限顯隱：Admin 看不到欄位規則編輯與高權限政策 Tab） */}
      <div role="tablist" className="flex flex-wrap gap-2 border-b border-border pb-2">
        <button
          type="button"
          role="tab"
          aria-selected={effectiveTab === "profile"}
          onClick={() => setActiveTab("profile")}
          className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
            effectiveTab === "profile"
              ? "bg-primary text-primary-foreground"
              : "text-muted-foreground hover:bg-secondary hover:text-foreground"
          }`}
        >
          {t("page.tabProfile")}
        </button>

        {canManageProfile && (
          <button
            type="button"
            role="tab"
            aria-selected={effectiveTab === "fieldSettings"}
            onClick={() => setActiveTab("fieldSettings")}
            className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
              effectiveTab === "fieldSettings"
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:bg-secondary hover:text-foreground"
            }`}
          >
            {t("page.tabFieldSettings")}
          </button>
        )}

        {canManagePolicies && (
          <button
            type="button"
            role="tab"
            aria-selected={effectiveTab === "policies"}
            onClick={() => setActiveTab("policies")}
            className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
              effectiveTab === "policies"
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:bg-secondary hover:text-foreground"
            }`}
          >
            {t("page.tabPolicies")}
          </button>
        )}
      </div>

      {effectiveTab === "profile" && <ClinicProfileForm canManage={canManageProfile} />}
      {effectiveTab === "fieldSettings" && canManageProfile && <FieldSettingsEditor />}
      {effectiveTab === "policies" && canManagePolicies && <SecurityPoliciesPanel />}
    </div>
  );
}
