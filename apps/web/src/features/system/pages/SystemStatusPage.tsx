import { AlertCircle, Database, RefreshCw, Server } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useHealthStatus } from "@/features/system/hooks/use-health-status";
import { ApiError } from "@/lib/api/http-client";

export function SystemStatusPage() {
  const { t } = useTranslation("common");
  const { data, isLoading, isFetching, isError, error, refetch } = useHealthStatus();

  const resolvedErrorMessage =
    error instanceof ApiError
      ? t(error.messageKey, { defaultValue: t("errors.common.unknown") })
      : t("errors.common.unknown");

  return (
    <section className="space-y-6">
      <Card>
        <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>{t("systemStatus.title")}</CardTitle>
            <CardDescription className="mt-1">{t("systemStatus.description")}</CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              void refetch();
            }}
            disabled={isFetching}
          >
            <RefreshCw
              className={`h-4 w-4 ${isFetching ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            {isFetching ? t("systemStatus.refreshing") : t("systemStatus.refresh")}
          </Button>
        </CardHeader>

        <CardContent>
          {isLoading && (
            <p className="text-sm text-muted-foreground">{t("systemStatus.refreshing")}</p>
          )}

          {isError && (
            <div
              role="alert"
              className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-medium">{t("systemStatus.errorTitle")}</p>
                <p>{resolvedErrorMessage}</p>
                {error instanceof ApiError && error.traceId && (
                  <p className="font-mono text-xs text-red-700">
                    {t("systemStatus.traceId")}: {error.traceId}
                  </p>
                )}
              </div>
            </div>
          )}

          {data && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-secondary/40 p-4">
                <span className="text-sm font-medium text-muted-foreground">
                  {t("systemStatus.overall")}:
                </span>
                <Badge variant={data.status === "ok" ? "success" : "warning"}>
                  {t(`systemStatus.statusLabels.${data.status}`)}
                </Badge>
                <span className="text-sm text-muted-foreground">
                  {t("systemStatus.environment")}:{" "}
                  <strong className="font-mono text-foreground">{data.environment}</strong>
                </span>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="flex items-center justify-between rounded-lg border border-border p-4">
                  <div className="flex items-center gap-2.5">
                    <Database className="h-4 w-4 text-primary" aria-hidden="true" />
                    <span className="text-sm font-medium">{t("systemStatus.database")}</span>
                  </div>
                  <Badge variant={data.services.database === "up" ? "success" : "destructive"}>
                    {t(`systemStatus.statusLabels.${data.services.database}`)}
                  </Badge>
                </div>

                <div className="flex items-center justify-between rounded-lg border border-border p-4">
                  <div className="flex items-center gap-2.5">
                    <Server className="h-4 w-4 text-primary" aria-hidden="true" />
                    <span className="text-sm font-medium">{t("systemStatus.redis")}</span>
                  </div>
                  <Badge variant={data.services.redis === "up" ? "success" : "destructive"}>
                    {t(`systemStatus.statusLabels.${data.services.redis}`)}
                  </Badge>
                </div>
              </div>

              <p className="font-mono text-xs text-muted-foreground">
                {t("systemStatus.traceId")}: {data.traceId}
              </p>
            </div>
          )}
        </CardContent>
      </Card>
    </section>
  );
}
