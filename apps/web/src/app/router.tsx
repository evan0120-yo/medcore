import { createBrowserRouter } from "react-router-dom";

import { AppShell } from "@/components/layout/AppShell";
import { AuditLogsPage } from "@/features/audit/pages/AuditLogsPage";
import { RequireAuth, RequireGuest, RootRedirect } from "@/features/auth/components/AuthGuard";
import { DashboardPage } from "@/features/auth/pages/DashboardPage";
import { ForceChangePasswordPage } from "@/features/auth/pages/ForceChangePasswordPage";
import { LoginPage } from "@/features/auth/pages/LoginPage";
import { ProfileSettingsPage } from "@/features/auth/pages/ProfileSettingsPage";
import { PlatformConsolePage } from "@/features/platform/pages/PlatformConsolePage";
import { PlatformLoginPage } from "@/features/platform/pages/PlatformLoginPage";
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
