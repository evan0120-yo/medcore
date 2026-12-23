import { LifeBuoy, UserPlus } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { TemporaryPasswordDialog } from "@/features/platform/components/TemporaryPasswordDialog";
import {
  useCreateClinicOwner,
  usePlatformClinicOwners,
  useRescueClinicOwner,
} from "@/features/platform/hooks/use-platform";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { PlatformClinicOwnerItemDto } from "@/lib/api/generated/types.gen";

interface PasswordModalState {
  ownerName: string;
  ownerEmail: string;
  temporaryPassword: string;
  rescueExpiresAt?: string | null;
}

export function PlatformConsolePage() {
  const { t } = useTranslation("platform");
  const { t: tCommon } = useTranslation("common");

  const { data, isLoading, isError, error } = usePlatformClinicOwners();
  const createOwner = useCreateClinicOwner();
  const rescueOwner = useRescueClinicOwner();

  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [rescueTarget, setRescueTarget] = useState<PlatformClinicOwnerItemDto | null>(null);
  const [rescueReason, setRescueReason] = useState("");
  const [passwordModal, setPasswordModal] = useState<PasswordModalState | null>(null);

  const handleCreateOwner = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    createOwner.mutate(
      { email: email.trim(), displayName: displayName.trim() },
      {
        onSuccess: (res) => {
          setEmail("");
          setDisplayName("");
          setPasswordModal({
            ownerName: res.owner.displayName,
            ownerEmail: res.owner.email,
            temporaryPassword: res.temporaryPassword,
          });
        },
      },
    );
  };

  const handleRescueSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!rescueTarget) {
      return;
    }
    rescueOwner.mutate(
      {
        userId: rescueTarget.id,
        payload: { reason: rescueReason.trim() },
      },
      {
        onSuccess: (res) => {
          setRescueTarget(null);
          setRescueReason("");
          setPasswordModal({
            ownerName: res.owner.displayName,
            ownerEmail: res.owner.email,
            temporaryPassword: res.temporaryPassword,
            rescueExpiresAt: res.rescueExpiresAt,
          });
        },
      },
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{t("console.title")}</h1>
        <p className="text-sm text-muted-foreground">{t("console.subtitle")}</p>
      </div>

      {/* 診所登入模式摘要 */}
      <Card>
        <CardHeader>
          <CardTitle>{t("console.clinicSummaryTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <p className="text-sm text-muted-foreground">{tCommon("common.loading")}</p>
          ) : isError ? (
            <p role="alert" className="text-sm text-destructive">
              {resolveApiErrorMessage(error, tCommon)}
            </p>
          ) : (
            data && (
              <div className="grid gap-4 sm:grid-cols-3">
                <div>
                  <p className="text-xs text-muted-foreground">{t("console.clinicName")}</p>
                  <p className="mt-1 text-sm font-medium">{data.clinicName}</p>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">
                    {t("console.passwordLoginStatus")}
                  </p>
                  <Badge
                    className="mt-1"
                    variant={data.allowPasswordLogin ? "success" : "secondary"}
                  >
                    {data.allowPasswordLogin ? t("console.enabled") : t("console.disabled")}
                  </Badge>
                </div>
                <div>
                  <p className="text-xs text-muted-foreground">{t("console.badgeLoginStatus")}</p>
                  <Badge className="mt-1" variant={data.allowBadgeLogin ? "success" : "secondary"}>
                    {data.allowBadgeLogin ? t("console.enabled") : t("console.disabled")}
                  </Badge>
                </div>
              </div>
            )
          )}
        </CardContent>
      </Card>

      {/* 新增診所負責人 */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <UserPlus className="h-5 w-5 text-primary" aria-hidden="true" />
            <CardTitle>{t("console.createOwnerTitle")}</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreateOwner} className="grid gap-4 sm:grid-cols-3 sm:items-end">
            <div className="space-y-2">
              <Label htmlFor="owner-email">{t("console.emailLabel")}</Label>
              <Input
                id="owner-email"
                type="email"
                placeholder={t("console.emailPlaceholder")}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={createOwner.isPending}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="owner-display-name">{t("console.displayNameLabel")}</Label>
              <Input
                id="owner-display-name"
                type="text"
                placeholder={t("console.displayNamePlaceholder")}
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                disabled={createOwner.isPending}
                required
              />
            </div>
            <Button type="submit" disabled={createOwner.isPending}>
              {createOwner.isPending ? t("console.creating") : t("console.createSubmit")}
            </Button>
          </form>

          {createOwner.isError && (
            <div
              role="alert"
              className="mt-3 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {resolveApiErrorMessage(createOwner.error, tCommon)}
            </div>
          )}
        </CardContent>
      </Card>

      {/* 診所負責人清單與 E6 救援 */}
      <Card>
        <CardHeader>
          <CardTitle>{t("console.ownersListTitle")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {!data || data.owners.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("console.ownersEmpty")}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs text-muted-foreground">
                    <th className="py-2 pr-4 font-medium">{t("console.tableName")}</th>
                    <th className="py-2 pr-4 font-medium">{t("console.tableEmail")}</th>
                    <th className="py-2 pr-4 font-medium">{t("console.tableStatus")}</th>
                    <th className="py-2 pr-4 font-medium">{t("console.tableBadge")}</th>
                    <th className="py-2 pr-4 font-medium">{t("console.tableRescue")}</th>
                    <th className="py-2 font-medium">{t("console.tableActions")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {data.owners.map((owner) => (
                    <tr key={owner.id}>
                      <td className="py-3 pr-4 font-medium">{owner.displayName}</td>
                      <td className="py-3 pr-4 text-muted-foreground">{owner.email}</td>
                      <td className="py-3 pr-4">
                        <div className="flex flex-wrap gap-1.5">
                          <Badge variant={owner.isActive ? "success" : "destructive"}>
                            {owner.isActive ? tCommon("common.active") : tCommon("common.inactive")}
                          </Badge>
                          {owner.mustChangePassword && (
                            <Badge variant="secondary">{t("console.mustChangeBadge")}</Badge>
                          )}
                        </div>
                      </td>
                      <td className="py-3 pr-4 font-mono text-xs text-muted-foreground">
                        {owner.hasBoundBadge && owner.badgeDisplayHint
                          ? owner.badgeDisplayHint
                          : "—"}
                      </td>
                      <td className="py-3 pr-4 text-xs text-muted-foreground">
                        {owner.passwordRescueExpiresAt
                          ? new Date(owner.passwordRescueExpiresAt).toLocaleString()
                          : "—"}
                      </td>
                      <td className="py-3">
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={!owner.isActive}
                          onClick={() => {
                            setRescueTarget(owner);
                            setRescueReason("");
                          }}
                        >
                          <LifeBuoy className="h-3.5 w-3.5" aria-hidden="true" />
                          {t("console.rescueBtn")}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {rescueTarget && (
            <form
              onSubmit={handleRescueSubmit}
              className="space-y-3 rounded-lg border border-amber-300 bg-amber-50/70 p-4"
            >
              <div>
                <h3 className="text-sm font-semibold text-amber-950">
                  {t("console.rescueFormTitle", { name: rescueTarget.displayName })}
                </h3>
                <CardDescription className="text-amber-900/80">
                  {rescueTarget.email}
                </CardDescription>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rescue-reason">{t("console.rescueReasonLabel")}</Label>
                <Input
                  id="rescue-reason"
                  type="text"
                  placeholder={t("console.rescueReasonPlaceholder")}
                  value={rescueReason}
                  onChange={(e) => setRescueReason(e.target.value)}
                  disabled={rescueOwner.isPending}
                  required
                />
              </div>

              {rescueOwner.isError && (
                <p role="alert" className="text-sm text-destructive">
                  {resolveApiErrorMessage(rescueOwner.error, tCommon)}
                </p>
              )}

              <div className="flex flex-wrap gap-2">
                <Button type="submit" disabled={rescueOwner.isPending}>
                  {rescueOwner.isPending ? t("console.rescuing") : t("console.rescueSubmit")}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setRescueTarget(null)}
                  disabled={rescueOwner.isPending}
                >
                  {tCommon("common.cancel")}
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>

      <TemporaryPasswordDialog
        open={passwordModal !== null}
        ownerName={passwordModal?.ownerName ?? ""}
        ownerEmail={passwordModal?.ownerEmail ?? ""}
        temporaryPassword={passwordModal?.temporaryPassword ?? ""}
        rescueExpiresAt={passwordModal?.rescueExpiresAt}
        onClose={() => setPasswordModal(null)}
      />
    </div>
  );
}
