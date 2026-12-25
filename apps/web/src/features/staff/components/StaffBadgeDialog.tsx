import { CreditCard, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useBindOrReplaceStaffBadge, useUnbindStaffBadge } from "@/features/staff/hooks/use-staff";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { StaffListItemDto } from "@/lib/api/generated/types.gen";

export interface StaffBadgeDialogProps {
  staff: StaffListItemDto | null;
  onClose: () => void;
}

/** 現場員工卡綁定／換綁（含臨時備用卡 E7）／掛失清空回收彈窗（對齊 01_03/D-13）。 */
export function StaffBadgeDialog({ staff, onClose }: StaffBadgeDialogProps) {
  const { t } = useTranslation("staff");
  const { t: tCommon } = useTranslation("common");

  const bindOrReplace = useBindOrReplaceStaffBadge();
  const unbind = useUnbindStaffBadge();

  const [badgeCode, setBadgeCode] = useState("");
  const [hasBoundBadge, setHasBoundBadge] = useState(staff?.hasBoundBadge ?? false);
  const [badgeHint, setBadgeHint] = useState<string | null>(staff?.badgeDisplayHint ?? null);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);

  if (!staff) {
    return null;
  }

  const handleBindSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setStatusNotice(null);
    const wasBound = hasBoundBadge;
    bindOrReplace.mutate(
      { userId: staff.id, payload: { badgeCode: badgeCode.trim() } },
      {
        onSuccess: (updated) => {
          setBadgeCode("");
          setHasBoundBadge(updated.hasBoundBadge);
          setBadgeHint(updated.badgeDisplayHint ?? null);
          setStatusNotice(
            wasBound ? t("badgeDialog.successReplaced") : t("badgeDialog.successBound"),
          );
        },
      },
    );
  };

  const handleUnbind = () => {
    setStatusNotice(null);
    unbind.mutate(staff.id, {
      onSuccess: (updated) => {
        setHasBoundBadge(updated.hasBoundBadge);
        setBadgeHint(updated.badgeDisplayHint ?? null);
        setStatusNotice(t("badgeDialog.successUnbound"));
      },
    });
  };

  const activeError = bindOrReplace.isError
    ? bindOrReplace.error
    : unbind.isError
      ? unbind.error
      : null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="staff-badge-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
    >
      <div className="w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-xl">
        <div className="flex items-center gap-2">
          <CreditCard className="h-5 w-5 text-primary" aria-hidden="true" />
          <h2 id="staff-badge-dialog-title" className="text-lg font-semibold">
            {t("badgeDialog.title")}
          </h2>
        </div>

        <p className="mt-1 text-sm text-muted-foreground">
          {staff.displayName} ({staff.email})
        </p>

        <div className="mt-4 rounded-lg border border-border bg-secondary/40 p-3 text-sm">
          <p className="text-xs text-muted-foreground">{t("badgeDialog.currentStatus")}</p>
          <p className="mt-1 font-medium">
            {hasBoundBadge && badgeHint
              ? t("badgeDialog.boundHint", { hint: badgeHint })
              : t("badgeDialog.notBound")}
          </p>
        </div>

        <form onSubmit={handleBindSubmit} className="mt-4 space-y-3">
          <div className="space-y-1.5">
            <Label htmlFor="staff-badge-code-input">{t("badgeDialog.inputLabel")}</Label>
            <Input
              id="staff-badge-code-input"
              value={badgeCode}
              onChange={(e) => setBadgeCode(e.target.value)}
              placeholder={t("badgeDialog.inputPlaceholder")}
              disabled={bindOrReplace.isPending || unbind.isPending}
              autoFocus
              required
            />
            <p className="text-xs text-muted-foreground">{t("badgeDialog.replaceHint")}</p>
          </div>

          <Button
            type="submit"
            disabled={bindOrReplace.isPending || unbind.isPending || !badgeCode.trim()}
            className="w-full"
          >
            {hasBoundBadge ? t("badgeDialog.replaceBtn") : t("badgeDialog.bindBtn")}
          </Button>
        </form>

        {hasBoundBadge && (
          <div className="mt-4 border-t border-border pt-4 space-y-2">
            <p className="text-xs text-muted-foreground">{t("badgeDialog.unbindHint")}</p>
            <Button
              type="button"
              variant="destructive"
              size="sm"
              onClick={handleUnbind}
              disabled={bindOrReplace.isPending || unbind.isPending}
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              {t("badgeDialog.unbindBtn")}
            </Button>
          </div>
        )}

        {statusNotice && (
          <div className="mt-4 rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
            {statusNotice}
          </div>
        )}

        {activeError && (
          <div
            role="alert"
            className="mt-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
          >
            {resolveApiErrorMessage(activeError, tCommon)}
          </div>
        )}

        <div className="mt-5 flex justify-end">
          <Button type="button" variant="outline" onClick={onClose}>
            {tCommon("common.close")}
          </Button>
        </div>
      </div>
    </div>
  );
}
