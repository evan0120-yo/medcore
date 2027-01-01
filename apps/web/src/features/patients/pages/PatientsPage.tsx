import { ArrowRight, ClipboardList, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useCurrentUser } from "@/features/auth/hooks/use-auth";
import { useClinicFieldSettings } from "@/features/clinic/hooks/use-clinic-settings";
import { AllergyAlertBadge } from "@/features/patients/components/AllergyAlertBadge";
import { AllergyDrawer } from "@/features/patients/components/AllergyDrawer";
import { PatientFormDialog } from "@/features/patients/components/PatientFormDialog";
import { PatientQuickSearchBar } from "@/features/patients/components/PatientQuickSearchBar";
import { usePatients } from "@/features/patients/hooks/use-patients";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { PatientDetailResponseDto } from "@/lib/api/generated/types.gen";

/** 病人主檔列表與五條件模糊快查頁（/patients；依《醫療法》第 70 條絕不提供刪除病人按鈕）。 */
export function PatientsPage() {
  const { t } = useTranslation("patients");
  const { t: tCommon } = useTranslation("common");
  const navigate = useNavigate();

  const { data: user } = useCurrentUser();
  const canManagePatients = Boolean(user?.permissions.includes("PATIENT_MANAGE"));
  const canViewAllergies = Boolean(
    user?.permissions.includes("ALLERGY_READ") || user?.permissions.includes("ALLERGY_EDIT"),
  );

  const [searchInput, setSearchInput] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [page, setPage] = useState(1);
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [activeAllergyPatientId, setActiveAllergyPatientId] = useState<string | null>(null);
  const [lastCreatedPatient, setLastCreatedPatient] = useState<PatientDetailResponseDto | null>(
    null,
  );

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchInput.trim());
      setPage(1);
    }, 120);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const { data: fieldSettingsData } = useClinicFieldSettings(canManagePatients);
  const { data, isLoading, isFetching, isError, error } = usePatients({
    q: debouncedQuery || undefined,
    page,
    pageSize: 20,
  });

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.pageSize)) : 1;

  const handleCreated = (created: PatientDetailResponseDto) => {
    setCreateDialogOpen(false);
    setLastCreatedPatient(created);
  };

  const handleSelectExistingPatient = (patientId: string) => {
    setCreateDialogOpen(false);
    void navigate(`/patients/${patientId}`);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <ClipboardList className="h-6 w-6 text-primary" aria-hidden="true" />
            <h1 className="text-2xl font-semibold tracking-tight">{t("page.title")}</h1>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">{t("page.subtitle")}</p>
        </div>

        {canManagePatients && (
          <Button type="button" onClick={() => setCreateDialogOpen(true)}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            {t("page.addPatientBtn")}
          </Button>
        )}
      </div>

      {lastCreatedPatient && (
        <div
          role="status"
          data-testid="patient-created-banner"
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
        >
          <span>
            {t("form.createSuccess", { chartNo: lastCreatedPatient.chartNo })}（
            {lastCreatedPatient.name}）
          </span>
          <Link to={`/patients/${lastCreatedPatient.id}`}>
            <Button type="button" variant="outline" size="sm">
              {t("page.actionViewDetail")}
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </Link>
        </div>
      )}

      {/* 五條件即時模糊快查列 */}
      <Card>
        <CardContent className="pt-6">
          <PatientQuickSearchBar
            value={searchInput}
            onChange={setSearchInput}
            onClear={() => {
              setSearchInput("");
              setDebouncedQuery("");
              setPage(1);
            }}
            isLoading={isFetching}
          />
        </CardContent>
      </Card>

      {/* 病人清單（嚴守防窺：絕不明文顯示過敏原或懷孕文字；嚴禁刪除按鈕） */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between gap-2">
          <CardTitle className="text-base">
            {data
              ? t("page.totalCount", {
                  total: data.total,
                  page: data.page,
                  totalPages,
                })
              : t("page.title")}
          </CardTitle>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={page <= 1 || isLoading}
              onClick={() => setPage((prev) => Math.max(1, prev - 1))}
            >
              {t("page.prevPage")}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={page >= totalPages || isLoading}
              onClick={() => setPage((prev) => prev + 1)}
            >
              {t("page.nextPage")}
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              {tCommon("common.loading")}
            </p>
          ) : isError ? (
            <p role="alert" className="text-sm text-destructive">
              {resolveApiErrorMessage(error, tCommon)}
            </p>
          ) : !data || data.items.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              {debouncedQuery ? t("search.noResults") : t("page.empty")}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs text-muted-foreground">
                    <th className="py-2 pr-3 font-medium">{t("page.tableChartNo")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableName")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableGender")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableBirthDate")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tablePhone")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableDocument")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableAlert")}</th>
                    <th className="py-2 font-medium">{t("page.tableActions")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {data.items.map((patient) => (
                    <tr key={patient.id} data-testid={`patient-row-${patient.chartNo}`}>
                      <td className="py-2.5 pr-3 whitespace-nowrap">
                        <Badge variant="secondary" className="font-mono text-xs">
                          {patient.chartNo}
                        </Badge>
                      </td>
                      <td className="py-2.5 pr-3 font-medium">
                        <Link
                          to={`/patients/${patient.id}`}
                          className="text-foreground hover:text-primary hover:underline"
                        >
                          {patient.name}
                        </Link>
                      </td>
                      <td className="py-2.5 pr-3 text-xs whitespace-nowrap">
                        {t(`gender.${patient.gender}`)}
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-xs whitespace-nowrap">
                        {patient.birthDate}
                      </td>
                      <td className="py-2.5 pr-3 text-xs whitespace-nowrap">
                        {patient.phone ?? "—"}
                      </td>
                      <td className="py-2.5 pr-3 text-xs whitespace-nowrap">
                        {patient.idType === "NONE" || !patient.idNumber ? (
                          <span className="text-muted-foreground">{t("page.noDocument")}</span>
                        ) : (
                          <span>
                            {t(`idType.${patient.idType}`)} ·{" "}
                            <span className="font-mono">{patient.idNumber}</span>
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 pr-3">
                        <AllergyAlertBadge
                          patientId={patient.id}
                          hasClinicalAlert={patient.hasClinicalAlert}
                          allergyStatus={patient.allergyStatus}
                          canViewAllergies={canViewAllergies}
                          onOpenDrawer={(id) => setActiveAllergyPatientId(id)}
                        />
                      </td>
                      <td className="py-2.5 whitespace-nowrap">
                        <Link to={`/patients/${patient.id}`}>
                          <Button type="button" variant="outline" size="sm">
                            {t("page.actionViewDetail")}
                          </Button>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      <PatientFormDialog
        open={createDialogOpen}
        fieldSettings={fieldSettingsData?.patientFields ?? []}
        onClose={() => setCreateDialogOpen(false)}
        onCreated={handleCreated}
        onSelectExistingPatient={handleSelectExistingPatient}
      />

      <AllergyDrawer
        patientId={activeAllergyPatientId}
        open={activeAllergyPatientId !== null}
        onClose={() => setActiveAllergyPatientId(null)}
      />
    </div>
  );
}
