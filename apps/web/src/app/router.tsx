import { createBrowserRouter } from "react-router-dom";

import { AppShell } from "@/components/layout/AppShell";
import { AuditLogsPage } from "@/features/audit/pages/AuditLogsPage";
import { RequireAuth, RequireGuest, RootRedirect } from "@/features/auth/components/AuthGuard";
import { DashboardPage } from "@/features/auth/pages/DashboardPage";
import { ForceChangePasswordPage } from "@/features/auth/pages/ForceChangePasswordPage";
import { LoginPage } from "@/features/auth/pages/LoginPage";
import { ProfileSettingsPage } from "@/features/auth/pages/ProfileSettingsPage";
import { ClinicSettingsPage } from "@/features/clinic/pages/ClinicSettingsPage";
import { PatientDetailPage } from "@/features/patients/pages/PatientDetailPage";
import { PatientsPage } from "@/features/patients/pages/PatientsPage";
import { PlatformConsolePage } from "@/features/platform/pages/PlatformConsolePage";
import { PlatformLoginPage } from "@/features/platform/pages/PlatformLoginPage";
import { RegistrationsPage } from "@/features/registrations/pages/RegistrationsPage";
import { ScheduleManagementPage } from "@/features/schedule/pages/ScheduleManagementPage";
import { StaffManagementPage } from "@/features/staff/pages/StaffManagementPage";
import { SystemStatusPage } from "@/features/system/pages/SystemStatusPage";

export const appRouter = createBrowserRouter([
  {
    path: "/",
    element: <AppShell />,
    children: [
      // 首頁 / 交由認證狀態智慧導流；原 01_01 聯調頁移至 /system-status 公開保留（對齊 D-18）
      {
        index: true,
        element: <RootRedirect />,
      },
      {
        path: "system-status",
        element: <SystemStatusPage />,
      },
      {
        element: <RequireGuest />,
        children: [
          {
            path: "login",
            element: <LoginPage />,
          },
          {
            path: "platform/login",
            element: <PlatformLoginPage />,
          },
        ],
      },
      {
        element: <RequireAuth allowPasswordChangeRequired />,
        children: [
          {
            path: "force-change-password",
            element: <ForceChangePasswordPage />,
          },
        ],
      },
      {
        element: <RequireAuth requiredScope="CLINIC" />,
        children: [
          {
            path: "dashboard",
            element: <DashboardPage />,
          },
          {
            path: "settings/profile",
            element: <ProfileSettingsPage />,
          },
        ],
      },
      {
        element: <RequireAuth requiredScope="CLINIC" requiredAnyPermissions={["PATIENT_READ"]} />,
        children: [
          {
            path: "patients",
            element: <PatientsPage />,
          },
          {
            path: "patients/:patientId",
            element: <PatientDetailPage />,
          },
        ],
      },
      {
        element: (
          <RequireAuth
            requiredScope="CLINIC"
            requiredAnyPermissions={[
              "REGISTRATION_MANAGE",
              "QUEUE_MANAGE",
              "CLINIC_SCHEDULE_MANAGE",
            ]}
          />
        ),
        children: [
          {
            path: "registrations",
            element: <RegistrationsPage />,
          },
        ],
      },
      {
        element: (
          <RequireAuth requiredScope="CLINIC" requiredAnyPermissions={["CLINIC_SCHEDULE_MANAGE"]} />
        ),
        children: [
          {
            path: "schedule",
            element: <ScheduleManagementPage />,
          },
        ],
      },
      {
        element: (
          <RequireAuth
            requiredScope="CLINIC"
            requiredAnyPermissions={[
              "CLINIC_PROFILE_READ",
              "CLINIC_PROFILE_MANAGE",
              "CLINIC_POLICY_MANAGE",
            ]}
          />
        ),
        children: [
          {
            path: "clinic/settings",
            element: <ClinicSettingsPage />,
          },
        ],
      },
      {
        element: (
          <RequireAuth
            requiredScope="CLINIC"
            requiredAnyPermissions={["STAFF_MANAGE_GENERAL", "STAFF_MANAGE_ALL"]}
          />
        ),
        children: [
          {
            path: "staff",
            element: <StaffManagementPage />,
          },
        ],
      },
      {
        element: (
          <RequireAuth
            requiredScope="CLINIC"
            requiredAnyPermissions={["AUDIT_READ_ALL", "AUDIT_READ_STAFF"]}
          />
        ),
        children: [
          {
            path: "audit-logs",
            element: <AuditLogsPage />,
          },
        ],
      },
      {
        element: (
          <RequireAuth
            requiredScope="PLATFORM"
            requiredAnyPermissions={["PLATFORM_OWNER_MANAGE"]}
          />
        ),
        children: [
          {
            path: "platform",
            element: <PlatformConsolePage />,
          },
        ],
      },
    ],
  },
]);
