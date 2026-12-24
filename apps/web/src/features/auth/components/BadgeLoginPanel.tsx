import { CreditCard } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useBadgeLogin } from "@/features/auth/hooks/use-auth";
import { resolveApiErrorMessage } from "@/lib/api/error-message";

export function BadgeLoginPanel() {
  const { t } = useTranslation("auth");
  const { t: tCommon } = useTranslation("common");
  const badgeLogin = useBadgeLogin();
  const [badgeCode, setBadgeCode] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = badgeCode.trim();
    if (!trimmed) {
      return;
    }
    badgeLogin.mutate(
      { badgeCode: trimmed },
      {
        onError: () => {
          setBadgeCode("");
          inputRef.current?.focus();
        },
      },
    );
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="clinic-badge-code" className="flex items-center gap-1.5">
          <CreditCard className="h-4 w-4 text-primary" aria-hidden="true" />
          {t("login.badgeLabel")}
        </Label>
        <Input
          ref={inputRef}
          id="clinic-badge-code"
          type="password"
          autoComplete="off"
          placeholder={t("login.badgePlaceholder")}
          value={badgeCode}
          onChange={(e) => setBadgeCode(e.target.value)}
          disabled={badgeLogin.isPending}
          required
        />
        <p className="text-xs text-muted-foreground">{t("login.badgeHint")}</p>
      </div>

      {badgeLogin.isError && (
        <div
          role="alert"
          className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
        >
          {resolveApiErrorMessage(badgeLogin.error, tCommon)}
        </div>
      )}

      <Button type="submit" className="w-full" disabled={badgeLogin.isPending}>
        {badgeLogin.isPending ? t("login.submitting") : t("login.submitBadge")}
      </Button>
    </form>
  );
}
