import { ShieldAlert } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  useClinicPolicies,
  useUpdateClinicPolicies,
} from "@/features/clinic/hooks/use-clinic-settings";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { OutpatientWorkflowMode } from "@/lib/api/generated/types.gen";

export function SecurityPoliciesPanel() {
  const { t } = useTranslation("clinic");
  const { t: tCommon } = useTranslation("common");

  const { data, isLoading, isError, error } = useClinicPolicies();
  const updatePolicies = useUpdateClinicPolicies();

  const [allowPasswordLogin, setAllowPasswordLogin] = useState(true);
  const [allowBadgeLogin, setAllowBadgeLogin] = useState(true);
  const [outpatientWorkflowMode, setOutpatientWorkflowMode] =
    useState<OutpatientWorkflowMode>("STRICT_SEPARATED");
  const [allowDoctorEditVitalSigns, setAllowDoctorEditVitalSigns] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    if (!data) {
      return;
    }
    setAllowPasswordLogin(data.allowPasswordLogin);
    setAllowBadgeLogin(data.allowBadgeLogin);
    setOutpatientWorkflowMode(data.outpatientWorkflowMode);
    setAllowDoctorEditVitalSigns(data.allowDoctorEditVitalSigns);
  }, [data]);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSavedNotice(false);
    updatePolicies.mutate(
      {
        allowPasswordLogin,
        allowBadgeLogin,
        outpatientWorkflowMode,
        allowDoctorEditVitalSigns,
      },
      {
        onSuccess: () => {
          setSavedNotice(true);
        },
      },
    );
  };

  if (isLoading) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-sm text-muted-foreground">
          {tCommon("common.loading")}
        </CardContent>
      </Card>
    );
  }

  if (isError || !data) {
    return (
      <Card>
        <CardContent className="py-6">
          <p role="alert" className="text-sm text-destructive">
            {resolveApiErrorMessage(error, tCommon)}
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-5 w-5 text-primary" aria-hidden="true" />
          <CardTitle>{t("policies.title")}</CardTitle>
        </div>
        <CardDescription>{t("policies.description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-lg border border-border bg-secondary/40 p-4">
            <p className="text-xs text-muted-foreground">{t("policies.metricsActiveOwners")}</p>
            <p className="mt-1 text-2xl font-semibold">{data.activeOwnerCount}</p>
          </div>
          <div className="rounded-lg border border-border bg-secondary/40 p-4">
            <p className="text-xs text-muted-foreground">{t("policies.metricsBadgedOwners")}</p>
            <div className="mt-1 flex items-center gap-2">
              <p className="text-2xl font-semibold">{data.activeBadgedOwnerCount}</p>
              <Badge variant={data.activeBadgedOwnerCount >= 1 ? "success" : "secondary"}>
                {data.activeBadgedOwnerCount >= 1 ? "E4 OK" : "E4"}
              </Badge>
            </div>
          </div>
        </div>

        {data.activeBadgedOwnerCount < 1 && (
          <div className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            {t("policies.e4Warning")}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <label className="flex items-start gap-3 rounded-lg border border-border p-4">
            <input
              type="checkbox"
              aria-label={t("policies.allowPasswordLogin")}
              checked={allowPasswordLogin}
              onChange={(e) => {
                setSavedNotice(false);
                setAllowPasswordLogin(e.target.checked);
              }}
              disabled={updatePolicies.isPending}
              className="mt-1"
            />
            <div>
              <p className="text-sm font-medium">{t("policies.allowPasswordLogin")}</p>
              <p className="text-xs text-muted-foreground">
                {t("policies.allowPasswordLoginDesc")}
              </p>
            </div>
          </label>

          <label className="flex items-start gap-3 rounded-lg border border-border p-4">
            <input
              type="checkbox"
              aria-label={t("policies.allowBadgeLogin")}
              checked={allowBadgeLogin}
              onChange={(e) => {
                setSavedNotice(false);
                setAllowBadgeLogin(e.target.checked);
              }}
              disabled={updatePolicies.isPending}
              className="mt-1"
            />
            <div>
              <p className="text-sm font-medium">{t("policies.allowBadgeLogin")}</p>
              <p className="text-xs text-muted-foreground">{t("policies.allowBadgeLoginDesc")}</p>
            </div>
          </label>

          <div className="space-y-3 pt-2">
            <h3 className="text-sm font-semibold">{t("policies.outpatientSectionTitle")}</h3>

            <fieldset className="space-y-2.5 rounded-lg border border-border p-4">
              <legend className="px-1 text-sm font-medium">
                {t("policies.outpatientWorkflowMode")}
              </legend>
              <p className="text-xs text-muted-foreground">
                {t("policies.outpatientWorkflowModeDesc")}
              </p>
              <div className="space-y-2 pt-1">
                <label className="flex items-start gap-2.5 text-sm">
                  <input
                    type="radio"
                    name="outpatientWorkflowMode"
                    value="STRICT_SEPARATED"
                    checked={outpatientWorkflowMode === "STRICT_SEPARATED"}
                    onChange={() => {
                      setSavedNotice(false);
                      setOutpatientWorkflowMode("STRICT_SEPARATED");
                    }}
                    disabled={updatePolicies.isPending}
                    className="mt-1"
                  />
                  <span>{t("policies.workflowStrictSeparated")}</span>
                </label>
                <label className="flex items-start gap-2.5 text-sm">
                  <input
                    type="radio"
                    name="outpatientWorkflowMode"
                    value="ALLOW_SKIP_CHECKIN"
                    checked={outpatientWorkflowMode === "ALLOW_SKIP_CHECKIN"}
                    onChange={() => {
                      setSavedNotice(false);
                      setOutpatientWorkflowMode("ALLOW_SKIP_CHECKIN");
                    }}
                    disabled={updatePolicies.isPending}
                    className="mt-1"
                  />
                  <span>{t("policies.workflowAllowSkipCheckin")}</span>
                </label>
              </div>
            </fieldset>

            <label className="flex items-start gap-3 rounded-lg border border-border p-4">
              <input
                type="checkbox"
                aria-label={t("policies.allowDoctorEditVitalSigns")}
                checked={allowDoctorEditVitalSigns}
                onChange={(e) => {
                  setSavedNotice(false);
                  setAllowDoctorEditVitalSigns(e.target.checked);
                }}
                disabled={updatePolicies.isPending}
                className="mt-1"
              />
              <div>
                <p className="text-sm font-medium">{t("policies.allowDoctorEditVitalSigns")}</p>
                <p className="text-xs text-muted-foreground">
                  {t("policies.allowDoctorEditVitalSignsDesc")}
                </p>
              </div>
            </label>
          </div>

          {savedNotice && (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
              {t("policies.saveSuccess")}
            </div>
          )}

          {updatePolicies.isError && (
            <div
              role="alert"
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {resolveApiErrorMessage(updatePolicies.error, tCommon)}
            </div>
          )}

          <div className="flex justify-end">
            <Button type="submit" disabled={updatePolicies.isPending}>
              {updatePolicies.isPending ? tCommon("common.saving") : tCommon("common.save")}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
