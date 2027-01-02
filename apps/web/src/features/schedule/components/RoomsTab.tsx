import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useCreateRoom, useRooms, useUpdateRoom } from "@/features/schedule/hooks/use-schedule";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { ClinicRoomDto } from "@/lib/api/generated/types.gen";

export function RoomsTab() {
  const { t } = useTranslation("schedule");
  const { t: tCommon } = useTranslation("common");

  // 預設僅顯示啟用中項目並附「顯示已停用」切換開關（對齊 02_02/D-03 Block 3）
  const [showInactive, setShowInactive] = useState(false);
  const { data, isLoading, isError, error } = useRooms(true);
  const createRoom = useCreateRoom();
  const updateRoom = useUpdateRoom();

  const [newName, setNewName] = useState("");
  const [newCode, setNewCode] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newSortOrder, setNewSortOrder] = useState("30");

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editCode, setEditCode] = useState("");
  const [editDesc, setEditDesc] = useState("");
  const [editSortOrder, setEditSortOrder] = useState("0");

  const [notice, setNotice] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const visibleRooms = (data?.items ?? []).filter((room) => showInactive || room.isActive);

  const handleCreate = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setNotice(null);
    setErrorMessage(null);
    const trimmedName = newName.trim();
    if (!trimmedName) {
      return;
    }
    createRoom.mutate(
      {
        name: trimmedName,
        roomCode: newCode.trim() || null,
        description: newDesc.trim() || null,
        sortOrder: Number(newSortOrder) || 0,
      },
      {
        onSuccess: (created) => {
          setNewName("");
          setNewCode("");
          setNewDesc("");
          setNotice(t("rooms.createdNotice", { name: created.name }));
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const startEdit = (room: ClinicRoomDto) => {
    setNotice(null);
    setErrorMessage(null);
    setEditingId(room.id);
    setEditName(room.name);
    setEditCode(room.roomCode ?? "");
    setEditDesc(room.description ?? "");
    setEditSortOrder(String(room.sortOrder));
  };

  const handleSaveEdit = (roomId: string) => {
    setNotice(null);
    setErrorMessage(null);
    const trimmedName = editName.trim();
    if (!trimmedName) {
      return;
    }
    updateRoom.mutate(
      {
        roomId,
        payload: {
          name: trimmedName,
          roomCode: editCode.trim() || null,
          description: editDesc.trim() || null,
          sortOrder: Number(editSortOrder) || 0,
        },
      },
      {
        onSuccess: (updated) => {
          setEditingId(null);
          setNotice(t("rooms.updatedNotice", { name: updated.name }));
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const handleToggleActive = (room: ClinicRoomDto) => {
    setNotice(null);
    setErrorMessage(null);
    updateRoom.mutate(
      {
        roomId: room.id,
        payload: { isActive: !room.isActive },
      },
      {
        onSuccess: (updated) => {
          setNotice(
            updated.isActive
              ? t("rooms.reactivatedNotice", { name: updated.name })
              : t("rooms.deactivatedNotice", { name: updated.name }),
          );
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  return (
    <div className="space-y-6">
      {notice && (
        <div
          role="status"
          data-testid="rooms-notice"
          className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900"
        >
          {notice}
        </div>
      )}
      {errorMessage && (
        <div
          role="alert"
          data-testid="rooms-error"
          className="rounded-md border border-destructive/40 bg-destructive/10 px-4 py-2.5 text-sm text-destructive"
        >
          {errorMessage}
        </div>
      )}

      {/* 新增診間卡片 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("rooms.addTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-5 sm:items-end">
            <div className="space-y-1.5">
              <Label htmlFor="room-create-name">{t("rooms.name")}</Label>
              <Input
                id="room-create-name"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder={t("rooms.namePlaceholder")}
                required
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="room-create-code">{t("rooms.roomCode")}</Label>
              <Input
                id="room-create-code"
                value={newCode}
                onChange={(e) => setNewCode(e.target.value)}
                placeholder={t("rooms.roomCodePlaceholder")}
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="room-create-desc">{t("rooms.description")}</Label>
              <Input
                id="room-create-desc"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
                placeholder={t("rooms.descriptionPlaceholder")}
              />
            </div>
            <div className="flex items-end gap-2">
              <div className="w-20 space-y-1.5">
                <Label htmlFor="room-create-sort">{t("rooms.sortOrder")}</Label>
                <Input
                  id="room-create-sort"
                  type="number"
                  min={0}
                  max={9999}
                  value={newSortOrder}
                  onChange={(e) => setNewSortOrder(e.target.value)}
                />
              </div>
              <Button
                type="submit"
                disabled={createRoom.isPending}
                data-testid="room-create-submit"
              >
                {t("rooms.addButton")}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* 診間列表（僅提供軟停用／重新啟用，嚴禁硬刪除） */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="text-base">{t("rooms.title")}</CardTitle>
            <CardDescription>{t("rooms.subtitle")}</CardDescription>
          </div>
          <label className="flex items-center gap-2 text-sm text-muted-foreground">
            <input
              id="rooms-show-inactive"
              type="checkbox"
              checked={showInactive}
              onChange={(e) => setShowInactive(e.target.checked)}
              className="h-4 w-4 rounded border-border"
            />
            {t("rooms.showInactive")}
          </label>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              {tCommon("common.loading")}
            </p>
          ) : isError ? (
            <p role="alert" className="text-sm text-destructive">
              {resolveApiErrorMessage(error, tCommon)}
            </p>
          ) : visibleRooms.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">{t("rooms.empty")}</p>
          ) : (
            <div className="divide-y divide-border" data-testid="rooms-list">
              {visibleRooms.map((room) => (
                <div
                  key={room.id}
                  data-testid={`room-row-${room.name}`}
                  className="flex flex-wrap items-center justify-between gap-3 py-3"
                >
                  {editingId === room.id ? (
                    <div className="grid w-full gap-3 sm:grid-cols-5 sm:items-end">
                      <Input
                        aria-label={t("rooms.name")}
                        value={editName}
                        onChange={(e) => setEditName(e.target.value)}
                      />
                      <Input
                        aria-label={t("rooms.roomCode")}
                        value={editCode}
                        onChange={(e) => setEditCode(e.target.value)}
                      />
                      <Input
                        aria-label={t("rooms.description")}
                        value={editDesc}
                        onChange={(e) => setEditDesc(e.target.value)}
                      />
                      <Input
                        aria-label={t("rooms.sortOrder")}
                        type="number"
                        min={0}
                        max={9999}
                        value={editSortOrder}
                        onChange={(e) => setEditSortOrder(e.target.value)}
                      />
                      <div className="flex gap-2">
                        <Button
                          type="button"
                          size="sm"
                          disabled={updateRoom.isPending}
                          onClick={() => handleSaveEdit(room.id)}
                        >
                          {tCommon("common.save")}
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => setEditingId(null)}
                        >
                          {tCommon("common.cancel")}
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2">
                          <span className="font-medium">{room.name}</span>
                          {room.roomCode && (
                            <Badge variant="secondary" className="text-xs font-mono">
                              {room.roomCode}
                            </Badge>
                          )}
                          <Badge
                            variant={room.isActive ? "success" : "secondary"}
                            className="text-xs"
                          >
                            {room.isActive ? tCommon("common.active") : tCommon("common.inactive")}
                          </Badge>
                        </div>
                        {room.description && (
                          <p className="text-xs text-muted-foreground">{room.description}</p>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => startEdit(room)}
                        >
                          {tCommon("common.edit")}
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          data-testid={`room-toggle-${room.name}`}
                          disabled={updateRoom.isPending}
                          onClick={() => handleToggleActive(room)}
                        >
                          {room.isActive ? t("rooms.deactivate") : t("rooms.reactivate")}
                        </Button>
                      </div>
                    </>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
