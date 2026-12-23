import { Shield } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { usePlatformLogin } from "@/features/platform/hooks/use-platform";
import { resolveApiErrorMessage } from "@/lib/api/error-message";

export function PlatformLoginPage() {
  const { t } = useTranslation("platform");
  const { t: tCommon } = useTranslation("common");
  const navigate = useNavigate();
  const platformLogin = usePlatformLogin();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    platformLogin.mutate(
      { email: email.trim(), password },
      {
        onSuccess: () => {
          void navigate("/platform", { replace: true });
        },
      },
    );
  };

  return (
    <div className="mx-auto max-w-md space-y-4">
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Shield className="h-5 w-5 text-primary" aria-hidden="true" />
            <CardTitle>{t("login.title")}</CardTitle>
          </div>
          <CardDescription>{t("login.subtitle")}</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="platform-login-email">{t("login.emailLabel")}</Label>
              <Input
                id="platform-login-email"
                type="email"
                autoComplete="username"
                placeholder={t("login.emailPlaceholder")}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={platformLogin.isPending}
                required
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="platform-login-password">{t("login.passwordLabel")}</Label>
              <Input
                id="platform-login-password"
                type="password"
                autoComplete="current-password"
                placeholder={t("login.passwordPlaceholder")}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={platformLogin.isPending}
                required
              />
            </div>

            {platformLogin.isError && (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                {resolveApiErrorMessage(platformLogin.error, tCommon)}
              </div>
            )}

            <Button type="submit" className="w-full" disabled={platformLogin.isPending}>
              {platformLogin.isPending ? t("login.submitting") : t("login.submit")}
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="text-center">
        <Link
          to="/login"
          className="text-xs text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
        >
          {t("login.backToClinicLogin")}
        </Link>
      </div>
    </div>
  );
}
