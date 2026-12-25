import { Check, Copy, KeyRound } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";

export interface TemporaryPasswordDialogProps {
  open: boolean;
  title?: string;
  warningText?: string;
  passwordLabel?: string;
  targetName: string;
  targetEmail: string;
  temporaryPassword: string;
  extraNote?: string | null;
  rescueExpiresAt?: string | null;
  onClose: () => void;
}

/** 共用一次性臨時密碼複製彈窗：供平台開通救援與員工建檔／重設密碼複用（對齊 01_02/D-17、01_03 §前端目錄結構）。 */
export function TemporaryPasswordDialog({
  open,
  title,
  warningText,
  passwordLabel,
  targetName,
  targetEmail,
  temporaryPassword,
  extraNote,
  rescueExpiresAt,
  onClose,
}: TemporaryPasswordDialogProps) {
  const { t: tPlatform } = useTranslation("platform");
  const { t: tCommon } = useTranslation("common");
  const [copied, setCopied] = useState(false);

  if (!open) {
    return null;
  }

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(temporaryPassword);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="temp-password-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
    >
      <div className="w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-xl">
        <div className="flex items-center gap-2">
          <KeyRound className="h-5 w-5 text-primary" aria-hidden="true" />
          <h2 id="temp-password-dialog-title" className="text-lg font-semibold">
            {title ?? tPlatform("console.tempPasswordDialogTitle")}
          </h2>
        </div>

        <p className="mt-2 text-sm text-muted-foreground">
          {targetName} ({targetEmail})
        </p>

        <div className="mt-4 rounded-md border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
          {warningText ?? tPlatform("console.tempPasswordWarning")}
        </div>

        <div className="mt-4 space-y-2">
          <p className="text-xs font-medium text-muted-foreground">
            {passwordLabel ?? tPlatform("console.tempPasswordLabel")}
          </p>
          <div className="flex items-center gap-2">
            <code
              data-testid="temporary-password-value"
              className="flex-1 rounded-md border border-border bg-secondary px-3 py-2 font-mono text-base font-semibold tracking-wider select-all"
            >
              {temporaryPassword}
            </code>
            <Button type="button" variant="outline" size="sm" onClick={() => void handleCopy()}>
              {copied ? (
                <>
                  <Check className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  {tCommon("common.copied")}
                </>
              ) : (
                <>
                  <Copy className="h-4 w-4" aria-hidden="true" />
                  {tCommon("common.copy")}
                </>
              )}
            </Button>
          </div>
        </div>

        {extraNote && <p className="mt-3 text-xs text-muted-foreground">{extraNote}</p>}

        {rescueExpiresAt && (
          <div className="mt-3 text-xs text-muted-foreground">
            <span>{tPlatform("console.rescueExpiresLabel")}：</span>
            <span className="font-mono">{new Date(rescueExpiresAt).toLocaleString()}</span>
          </div>
        )}

        <div className="mt-6 flex justify-end">
          <Button type="button" onClick={onClose}>
            {tCommon("common.close")}
          </Button>
        </div>
      </div>
    </div>
  );
}
