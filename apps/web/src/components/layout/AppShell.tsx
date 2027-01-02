import { Activity, LogOut } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";

import { LocaleSwitcher } from "@/components/layout/LocaleSwitcher";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useCurrentUser, useLogout } from "@/features/auth/hooks/use-auth";

export function AppShell() {
  const { t } = useTranslation("common");
  const location = useLocation();
  const navigate = useNavigate();
  const { data: user } = useCurrentUser();
  const logout = useLogout();

  const handleLogout = () => {
    const loginPath = user?.accountScope === "PLATFORM" ? "/platform/login" : "/login";
    logout.mutate(undefined, {
      onSuccess: () => {
        void navigate(loginPath, { replace: true });
      },
    });
  };

  const isClinicActiveUser =
    user !== null &&
    user !== undefined &&
    !user.mustChangePassword &&
    user.accountScope === "CLINIC";

  const canReadPatients = isClinicActiveUser && user.permissions.includes("PATIENT_READ");
  const canAccessRegistrations =
    isClinicActiveUser &&
    (user.permissions.includes("REGISTRATION_MANAGE") ||
      user.permissions.includes("QUEUE_MANAGE") ||
      user.permissions.includes("CLINIC_SCHEDULE_MANAGE"));
  const canManageSchedule =
    isClinicActiveUser && user.permissions.includes("CLINIC_SCHEDULE_MANAGE");

  const canOpenClinicSettings =
    isClinicActiveUser &&
    (user.permissions.includes("CLINIC_PROFILE_READ") ||
      user.permissions.includes("CLINIC_PROFILE_MANAGE") ||
      user.permissions.includes("CLINIC_POLICY_MANAGE"));

  const canManageStaff =
    isClinicActiveUser &&
    (user.permissions.includes("STAFF_MANAGE_GENERAL") ||
      user.permissions.includes("STAFF_MANAGE_ALL"));

  const canReadAudit =
    isClinicActiveUser &&
    (user.permissions.includes("AUDIT_READ_ALL") || user.permissions.includes("AUDIT_READ_STAFF"));

  const isNavActive = (path: string) =>
    location.pathname === path || location.pathname.startsWith(`${path}/`);

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="border-b border-border bg-card">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-4">
            <Link to="/" className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                <Activity className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <p className="text-sm font-semibold leading-tight">{t("app.name")}</p>
                <p className="text-xs text-muted-foreground">{t("app.subtitle")}</p>
              </div>
            </Link>

            {user && !user.mustChangePassword && (
              <nav aria-label="Main navigation" className="flex flex-wrap items-center gap-1">
                {user.accountScope === "CLINIC" && (
                  <>
                    <Link
                      to="/dashboard"
                      className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                        isNavActive("/dashboard")
                          ? "bg-secondary text-foreground"
                          : "text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      {t("nav.dashboard")}
                    </Link>
                    {canReadPatients && (
                      <Link
                        to="/patients"
                        className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                          isNavActive("/patients")
                            ? "bg-secondary text-foreground"
                            : "text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        {t("nav.patients")}
                      </Link>
                    )}
                    {canAccessRegistrations && (
                      <Link
                        to="/registrations"
                        className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                          isNavActive("/registrations")
                            ? "bg-secondary text-foreground"
                            : "text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        {t("nav.registrations")}
                      </Link>
                    )}
                    {canManageSchedule && (
                      <Link
                        to="/schedule"
                        className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                          isNavActive("/schedule")
                            ? "bg-secondary text-foreground"
                            : "text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        {t("nav.schedule")}
                      </Link>
                    )}
                    {canOpenClinicSettings && (
                      <Link
                        to="/clinic/settings"
                        className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                          isNavActive("/clinic/settings")
                            ? "bg-secondary text-foreground"
                            : "text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        {t("nav.clinicSettings")}
                      </Link>
                    )}
                    {canManageStaff && (
                      <Link
                        to="/staff"
                        className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                          isNavActive("/staff")
                            ? "bg-secondary text-foreground"
                            : "text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        {t("nav.staffManagement")}
                      </Link>
                    )}
                    <Link
                      to="/settings/profile"
                      className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                        isNavActive("/settings/profile")
                          ? "bg-secondary text-foreground"
                          : "text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      {t("nav.profile")}
                    </Link>
                    {canReadAudit && (
                      <Link
                        to="/audit-logs"
                        className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                          isNavActive("/audit-logs")
                            ? "bg-secondary text-foreground"
                            : "text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        {t("nav.auditLogs")}
                      </Link>
                    )}
                  </>
                )}
                {user.accountScope === "PLATFORM" && (
                  <Link
                    to="/platform"
                    className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
                      isNavActive("/platform")
                        ? "bg-secondary text-foreground"
                        : "text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {t("nav.platformConsole")}
                  </Link>
                )}
              </nav>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {user && (
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium text-foreground">{user.displayName}</span>
                <Badge variant="secondary" className="text-xs">
                  {user.accountScope === "PLATFORM"
                    ? t("roles.PLATFORM_ADMIN")
                    : user.roles[0]
                      ? t(`roles.${user.roles[0]}`)
                      : user.accountScope}
                </Badge>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleLogout}
                  disabled={logout.isPending}
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  {logout.isPending ? t("nav.loggingOut") : t("nav.logout")}
                </Button>
              </div>
            )}
            <LocaleSwitcher />
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
        <Outlet />
      </main>
    </div>
  );
}
