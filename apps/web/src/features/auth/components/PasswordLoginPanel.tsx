import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { usePasswordLogin } from "@/features/auth/hooks/use-auth";
import { resolveApiErrorMessage } from "@/lib/api/error-message";

export interface PasswordLoginPanelProps {
  isRescueMode?: boolean;
}

export function PasswordLoginPanel({ isRescueMode = false }: PasswordLoginPanelProps) {
  const { t } = useTranslation("auth");
  const { t: tCommon } = useTranslation("common");
  const passwordLogin = usePasswordLogin();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    passwordLogin.mutate({ email: email.trim(), password });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {isRescueMode && (
        <div className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          {t("login.rescueNotice")}
        </div>
      )}

      <div className="space-y-2">
        <Label htmlFor="clinic-login-email">{t("login.emailLabel")}</Label>
        <Input
          id="clinic-login-email"
          type="email"
          autoComplete="username"
          placeholder={t("login.emailPlaceholder")}
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          disabled={passwordLogin.isPending}
          required
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="clinic-login-password">{t("login.passwordLabel")}</Label>
        <Input
          id="clinic-login-password"
          type="password"
          autoComplete="current-password"
          placeholder={t("login.passwordPlaceholder")}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          disabled={passwordLogin.isPending}
          required
        />
      </div>

      {passwordLogin.isError && (
        <div
          role="alert"
          className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
        >
          {resolveApiErrorMessage(passwordLogin.error, tCommon)}
        </div>
      )}

      <Button type="submit" className="w-full" disabled={passwordLogin.isPending}>
        {passwordLogin.isPending ? t("login.submitting") : t("login.submitPassword")}
      </Button>
    </form>
  );
}
