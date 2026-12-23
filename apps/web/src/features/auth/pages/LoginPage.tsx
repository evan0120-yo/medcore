import { ShieldAlert, Stethoscope } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { BadgeLoginPanel } from "@/features/auth/components/BadgeLoginPanel";
import { PasswordLoginPanel } from "@/features/auth/components/PasswordLoginPanel";
import { useLoginOptions } from "@/features/auth/hooks/use-auth";
import { isSupportedLocale } from "@/lib/i18n/i18n";
import { LOCALE_STORAGE_KEY, useLocaleStore } from "@/stores/locale-store";

type LoginTab = "password" | "badge";

export function LoginPage() {
  const { t } = useTranslation("auth");
  const { t: tCommon } = useTranslation("common");
  const { data: options, isLoading } = useLoginOptions();
  const setLocale = useLocaleStore((state) => state.setLocale);
  const [selectedTab, setSelectedTab] = useState<LoginTab>("password");
  const [showRescuePanel, setShowRescuePanel] = useState(false);

  // 若本地尚未由使用者手動選過語系，未登入前依診所預設語系初始化（對齊 D-10、D-18）
  useEffect(() => {
    if (!options?.defaultLocale || !isSupportedLocale(options.defaultLocale)) {
      return;
    }
    const stored =
      typeof window !== "undefined" ? window.localStorage.getItem(LOCALE_STORAGE_KEY) : null;
    if (!stored) {
      setLocale(options.defaultLocale);
    }
  }, [options?.defaultLocale, setLocale]);

  const allowPassword = options?.allowPasswordLogin ?? true;
  const allowBadge = options?.allowBadgeLogin ?? true;

  const activeTab: LoginTab =
    allowPassword && allowBadge ? selectedTab : allowBadge ? "badge" : "password";

  return (
    <div className="mx-auto max-w-md space-y-4">
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Stethoscope className="h-5 w-5 text-primary" aria-hidden="true" />
              <CardTitle>{t("login.title")}</CardTitle>
            </div>
            {options?.clinicName && <Badge variant="secondary">{options.clinicName}</Badge>}
          </div>
          <CardDescription>{t("login.subtitle")}</CardDescription>
        </CardHeader>

        <CardContent className="space-y-5">
          {isLoading ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              {tCommon("common.loading")}
            </p>
          ) : !allowPassword && !allowBadge ? (
            <div className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
              {t("login.noMethodAvailable")}
            </div>
          ) : (
            <>
              {allowPassword && allowBadge && (
                <div className="grid grid-cols-2 gap-2 rounded-lg bg-secondary p-1" role="tablist">
                  <button
                    type="button"
                    role="tab"
                    aria-selected={activeTab === "password"}
                    onClick={() => setSelectedTab("password")}
                    className={`rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                      activeTab === "password"
                        ? "bg-card text-foreground shadow-xs"
                        : "text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {t("login.tabPassword")}
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={activeTab === "badge"}
                    onClick={() => setSelectedTab("badge")}
                    className={`rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                      activeTab === "badge"
                        ? "bg-card text-foreground shadow-xs"
                        : "text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {t("login.tabBadge")}
                  </button>
                </div>
              )}

              {activeTab === "password" && allowPassword && <PasswordLoginPanel />}
              {activeTab === "badge" && allowBadge && <BadgeLoginPanel />}

              {/* 僅員工卡登入模式時提供不顯眼的 E6 負責人緊急救援帳密折疊入口（對齊 D-10 Block 3） */}
              {!allowPassword && (
                <div className="border-t border-border pt-3">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="w-full text-xs text-muted-foreground"
                    onClick={() => setShowRescuePanel((prev) => !prev)}
                  >
                    <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                    {showRescuePanel ? t("login.rescueToggleHide") : t("login.rescueToggleShow")}
                  </Button>
                  {showRescuePanel && (
                    <div className="mt-4">
                      <PasswordLoginPanel isRescueMode />
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>

      <div className="text-center">
        <Link
          to="/platform/login"
          className="text-xs text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
        >
          {t("login.platformEntryLink")}
        </Link>
      </div>
    </div>
  );
}
