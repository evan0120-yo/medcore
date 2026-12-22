import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { ErrorBoundary, type FallbackProps } from "react-error-boundary";
import { I18nextProvider, useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { i18n } from "@/lib/i18n/i18n";

function ErrorFallback({ resetErrorBoundary }: FallbackProps) {
  const { t } = useTranslation("common");

  return (
    <div
      role="alert"
      className="mx-auto mt-16 max-w-md rounded-xl border border-border bg-card p-6 text-center shadow-sm"
    >
      <h1 className="text-lg font-semibold">{t("errorBoundary.title")}</h1>
      <p className="mt-2 text-sm text-muted-foreground">{t("errorBoundary.description")}</p>
      <Button type="button" className="mt-4" onClick={resetErrorBoundary}>
        {t("errorBoundary.retry")}
      </Button>
    </div>
  );
}

export function AppProviders({ children }: { children: ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 10_000,
            refetchOnWindowFocus: false,
          },
        },
      }),
  );

  return (
    <I18nextProvider i18n={i18n}>
      <ErrorBoundary FallbackComponent={ErrorFallback}>
        <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
      </ErrorBoundary>
    </I18nextProvider>
  );
}
