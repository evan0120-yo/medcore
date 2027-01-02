import { X } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useCancelRegistration } from "@/features/registrations/hooks/use-registrations";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { RegistrationItemDto } from "@/lib/api/generated/types.gen";

export interface CancelRegistrationDialogProps {
  registration: RegistrationItemDto | null;
  onClose: () => void;
  onCancelled: (cancelled: RegistrationItemDto) => void;
}

/** 安全退掛確認彈窗（僅轉 CANCELLED、原號序永不回填，對齊 TC-041、TC-042）。 */
export function CancelRegistrationDialog({
  registration,
  onClose,
  onCancelled,
}: CancelRegistrationDialogProps) {
  const { t } = useTranslation("registrations");
  const { t: tCommon } = useTranslation("common");

  const cancelMutation = useCancelRegistration();
  const [reason, setReason] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (registration) {
      setReason("");
      setErrorMessage(null);
      cancelMutation.reset();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [registration?.id]);

  if (!registration) {
    return null;
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);
    cancelMutation.mutate(
      {
        registrationId: registration.id,
        payload: { reason: reason.trim() || null },
      },
      {
        onSuccess: (cancelled) => {
          onCancelled(cancelled);
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const sessionLabel = `${registration.sessionDate} ${registration.roomNameSnapshot}（${registration.shiftNameSnapshot}）`;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={t("cancel.title")}
      data-testid="cancel-registration-dialog"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="w-full max-w-md rounded-lg border border-border bg-card shadow-lg">
        <div className="flex items-start justify-between border-b border-border px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-destructive">{t("cancel.title")}</h2>
            <p className="mt-0.5 text-xs text-muted-foreground">{t("cancel.subtitle")}</p>
          </div>
          <Button type="button" size="sm" variant="outline" onClick={onClose}>
            <X className="h-4 w-4" aria-hidden="true" />
            <span className="sr-only">{tCommon("common.close")}</span>
          </Button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 px-5 py-4">
          <div className="rounded-md border border-border bg-muted/40 px-3 py-2 text-xs text-foreground">
            {t("cancel.targetSummary", {
              name: registration.patientName,
              chartNo: registration.patientChartNo,
              session: sessionLabel,
              seq: registration.sequenceNo,
            })}
          </div>

          {errorMessage && (
            <div
              role="alert"
              data-testid="cancel-registration-error"
              className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {errorMessage}
            </div>
          )}

          <div className="space-y-1.5">
            <Label htmlFor="cancel-reg-reason">{t("cancel.reasonLabel")}</Label>
            <Input
              id="cancel-reg-reason"
              data-testid="cancel-registration-reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={t("cancel.reasonPlaceholder")}
            />
          </div>

          <div className="flex justify-end gap-2 border-t border-border pt-3">
            <Button type="button" variant="outline" size="sm" onClick={onClose}>
              {tCommon("common.cancel")}
            </Button>
            <Button
              type="submit"
              size="sm"
              variant="destructive"
              data-testid="cancel-registration-confirm"
              disabled={cancelMutation.isPending}
            >
              {cancelMutation.isPending ? t("cancel.submitting") : t("cancel.confirmButton")}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
