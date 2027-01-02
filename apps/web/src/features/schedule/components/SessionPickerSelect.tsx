import { useTranslation } from "react-i18next";

import { Select } from "@/components/ui/select";
import type { ClinicSessionDto } from "@/lib/api/generated/types.gen";

export interface SessionPickerSelectProps {
  id?: string;
  sessions: ClinicSessionDto[];
  value: string;
  onChange: (sessionId: string) => void;
  onlyOpen?: boolean;
  disabled?: boolean;
}

/** 預抽共用元件：供 02_03 掛號與改掛作業直接複用挑選門診診次（對齊 02_02 開發文件 §前端模組架構）。 */
export function SessionPickerSelect({
  id,
  sessions,
  value,
  onChange,
  onlyOpen = true,
  disabled = false,
}: SessionPickerSelectProps) {
  const { t } = useTranslation("schedule");
  const options = onlyOpen ? sessions.filter((s) => s.status === "OPEN") : sessions;

  return (
    <Select id={id} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
      <option value="">{t("sessions.pickerPlaceholder")}</option>
      {options.map((session) => (
        <option key={session.id} value={session.id}>
          {`${session.sessionDate} ${session.shiftNameSnapshot}（${session.startTime}–${session.endTime}）｜${session.roomNameSnapshot}｜${session.practitionerNameSnapshot}`}
        </option>
      ))}
    </Select>
  );
}
