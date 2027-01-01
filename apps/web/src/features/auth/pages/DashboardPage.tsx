import { ArrowRight, Building2, ClipboardList, ShieldCheck, UserCog, Users } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useCurrentUser } from "@/features/auth/hooks/use-auth";

export function DashboardPage() {
  const { t } = useTranslation("auth");
  const { t: tCommon } = useTranslation("common");
  const { data: user } = useCurrentUser();

  if (!user) {
    return null;
  }

  const canReadPatients = user.permissions.includes("PATIENT_READ");

  const canOpenClinicSettings =
    user.permissions.includes("CLINIC_PROFILE_READ") ||
    user.permissions.includes("CLINIC_PROFILE_MANAGE") ||
    user.permissions.includes("CLINIC_POLICY_MANAGE");

  const canManageStaff =
    user.permissions.includes("STAFF_MANAGE_GENERAL") ||
    user.permissions.includes("STAFF_MANAGE_ALL");

  const canReadAudit =
    user.permissions.includes("AUDIT_READ_ALL") || user.permissions.includes("AUDIT_READ_STAFF");

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-2xl font-semibold tracking-tight">{t("dashboard.title")}</h1>
          {user.clinicName && <Badge variant="secondary">{user.clinicName}</Badge>}
        </div>
        <p className="text-sm text-muted-foreground">
          {t("dashboard.welcome", { name: user.displayName })}
        </p>
      </div>

      {user.isUsingRescueChannel && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          {t("dashboard.rescueBanner")}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>{t("dashboard.rolesTitle")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {user.roles.map((role) => (
              <Badge key={role} variant="default">
                {tCommon(`roles.${role}`)}
              </Badge>
            ))}
          </div>
          <div>
            <p className="mb-2 text-xs font-medium text-muted-foreground">
              {t("dashboard.permissionsTitle")}
            </p>
            <div className="flex flex-wrap gap-1.5">
              {user.permissions.map((perm) => (
                <Badge key={perm} variant="secondary" className="font-mono text-xs">
                  {perm}
                </Badge>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="space-y-3">
        <h2 className="text-base font-semibold">{t("dashboard.quickLinksTitle")}</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          {canReadPatients && (
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <ClipboardList className="h-5 w-5 text-primary" aria-hidden="true" />
                  <CardTitle>{t("dashboard.patientsCardTitle")}</CardTitle>
                </div>
                <CardDescription>{t("dashboard.patientsCardDesc")}</CardDescription>
              </CardHeader>
              <CardContent>
                <Link to="/patients">
                  <Button variant="outline" size="sm">
                    {t("dashboard.openAction")}
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </Link>
              </CardContent>
            </Card>
          )}

          {canOpenClinicSettings && (
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <Building2 className="h-5 w-5 text-primary" aria-hidden="true" />
                  <CardTitle>{t("dashboard.clinicCardTitle")}</CardTitle>
                </div>
                <CardDescription>{t("dashboard.clinicCardDesc")}</CardDescription>
              </CardHeader>
              <CardContent>
                <Link to="/clinic/settings">
                  <Button variant="outline" size="sm">
                    {t("dashboard.openAction")}
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </Link>
              </CardContent>
            </Card>
          )}

          {canManageStaff && (
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <Users className="h-5 w-5 text-primary" aria-hidden="true" />
                  <CardTitle>{t("dashboard.staffCardTitle")}</CardTitle>
                </div>
                <CardDescription>{t("dashboard.staffCardDesc")}</CardDescription>
              </CardHeader>
              <CardContent>
                <Link to="/staff">
                  <Button variant="outline" size="sm">
                    {t("dashboard.openAction")}
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </Link>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <UserCog className="h-5 w-5 text-primary" aria-hidden="true" />
                <CardTitle>{t("dashboard.profileCardTitle")}</CardTitle>
              </div>
              <CardDescription>{t("dashboard.profileCardDesc")}</CardDescription>
            </CardHeader>
            <CardContent>
              <Link to="/settings/profile">
                <Button variant="outline" size="sm">
                  {t("dashboard.openAction")}
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </Link>
            </CardContent>
          </Card>

          {canReadAudit && (
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-5 w-5 text-primary" aria-hidden="true" />
                  <CardTitle>{t("dashboard.auditCardTitle")}</CardTitle>
                </div>
                <CardDescription>{t("dashboard.auditCardDesc")}</CardDescription>
              </CardHeader>
              <CardContent>
                <Link to="/audit-logs">
                  <Button variant="outline" size="sm">
                    {t("dashboard.openAction")}
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </Link>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
