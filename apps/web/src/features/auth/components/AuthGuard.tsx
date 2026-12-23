import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, Outlet } from "react-router-dom";

import { useCurrentUser } from "@/features/auth/hooks/use-auth";
import type { AccountScope, Permission } from "@/lib/api/generated/types.gen";

export interface RequireAuthProps {
  allowPasswordChangeRequired?: boolean;
  requiredScope?: AccountScope;
  requiredAnyPermissions?: Permission[];
  children?: ReactNode;
}

function GuardLoading() {
  const { t } = useTranslation("common");
  return (
    <div className="flex min-h-[240px] items-center justify-center text-sm text-muted-foreground">
      {t("common.loading")}
    </div>
  );
}

/** 前後端雙重鎖門之前端守門：阻擋未登入、強制改密繞過（E12）與跨層級／無權限路由（對齊 D-14）。 */
export function RequireAuth({
  allowPasswordChangeRequired = false,
  requiredScope,
  requiredAnyPermissions,
  children,
}: RequireAuthProps) {
  const { data: user, isLoading } = useCurrentUser();

  if (isLoading) {
    return <GuardLoading />;
  }

  if (!user) {
    const loginPath = requiredScope === "PLATFORM" ? "/platform/login" : "/login";
    return <Navigate to={loginPath} replace />;
  }

  // E12：尚未完成首登／重設強制改密，無條件鎖導回 /force-change-password
  if (user.mustChangePassword && !allowPasswordChangeRequired) {
    return <Navigate to="/force-change-password" replace />;
  }

  // 已完成改密者不應停留在強制改密頁
  if (!user.mustChangePassword && allowPasswordChangeRequired) {
    return <Navigate to={user.accountScope === "PLATFORM" ? "/platform" : "/dashboard"} replace />;
  }

  if (requiredScope && user.accountScope !== requiredScope) {
    return <Navigate to={user.accountScope === "PLATFORM" ? "/platform" : "/dashboard"} replace />;
  }

  if (requiredAnyPermissions && requiredAnyPermissions.length > 0) {
    const hasPermission = requiredAnyPermissions.some((perm) => user.permissions.includes(perm));
    if (!hasPermission) {
      return (
        <Navigate to={user.accountScope === "PLATFORM" ? "/platform" : "/dashboard"} replace />
      );
    }
  }

  return children ? <>{children}</> : <Outlet />;
}

/** 訪客路由守門：已登入者自動導回所屬工作台或強制改密頁。 */
export function RequireGuest({ children }: { children?: ReactNode }) {
  const { data: user, isLoading } = useCurrentUser();

  if (isLoading) {
    return <GuardLoading />;
  }

  if (user) {
    if (user.mustChangePassword) {
      return <Navigate to="/force-change-password" replace />;
    }
    return <Navigate to={user.accountScope === "PLATFORM" ? "/platform" : "/dashboard"} replace />;
  }

  return children ? <>{children}</> : <Outlet />;
}

/** 首頁 / 智慧認證導流（對齊 01_02/D-18）。 */
export function RootRedirect() {
  const { data: user, isLoading } = useCurrentUser();

  if (isLoading) {
    return <GuardLoading />;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (user.mustChangePassword) {
    return <Navigate to="/force-change-password" replace />;
  }
  return <Navigate to={user.accountScope === "PLATFORM" ? "/platform" : "/dashboard"} replace />;
}
