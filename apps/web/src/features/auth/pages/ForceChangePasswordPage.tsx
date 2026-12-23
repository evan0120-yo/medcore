import { KeyRound } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useChangePassword } from "@/features/auth/hooks/use-auth";
import { resolveApiErrorMessage } from "@/lib/api/error-message";

export function ForceChangePasswordPage() {
  const { t } = useTranslation("auth");
  const { t: tCommon } = useTranslation("common");
  const navigate = useNavigate();
  const changePassword = useChangePassword();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLocalError(null);
    if (newPassword !== confirmPassword) {
      setLocalError(t("forceChangePassword.mismatchError"));
      return;
    }

    changePassword.mutate(
      { currentPassword, newPassword },
      {
        onSuccess: (updatedUser) => {
          void navigate(updatedUser.accountScope === "PLATFORM" ? "/platform" : "/dashboard", {
            replace: true,
          });
        },
      },
    );
  };

  return (
    <div className="mx-auto max-w-md">
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <KeyRound className="h-5 w-5 text-primary" aria-hidden="true" />
            <CardTitle>{t("forceChangePassword.title")}</CardTitle>
          </div>
          <CardDescription>{t("forceChangePassword.description")}</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="force-current-password">
                {t("forceChangePassword.currentPasswordLabel")}
              </Label>
              <Input
                id="force-current-password"
                type="password"
                autoComplete="current-password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                disabled={changePassword.isPending}
                required
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="force-new-password">
                {t("forceChangePassword.newPasswordLabel")}
              </Label>
              <Input
                id="force-new-password"
                type="password"
                autoComplete="new-password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                disabled={changePassword.isPending}
                required
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="force-confirm-password">
                {t("forceChangePassword.confirmPasswordLabel")}
              </Label>
              <Input
                id="force-confirm-password"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                disabled={changePassword.isPending}
                required
              />
            </div>

            {(localError || changePassword.isError) && (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                {localError ?? resolveApiErrorMessage(changePassword.error, tCommon)}
              </div>
            )}

            <Button type="submit" className="w-full" disabled={changePassword.isPending}>
              {changePassword.isPending
                ? t("forceChangePassword.submitting")
                : t("forceChangePassword.submit")}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
