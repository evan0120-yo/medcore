import { CalendarDays } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { RoomsTab } from "@/features/schedule/components/RoomsTab";
import { SessionsTab } from "@/features/schedule/components/SessionsTab";
import { ShiftTemplatesTab } from "@/features/schedule/components/ShiftTemplatesTab";
import { WeeklyTemplatesTab } from "@/features/schedule/components/WeeklyTemplatesTab";

type ScheduleTabKey = "sessions" | "rooms" | "shifts" | "weekly";

export function ScheduleManagementPage() {
  const { t } = useTranslation("schedule");
  const [activeTab, setActiveTab] = useState<ScheduleTabKey>("sessions");

  const tabs: { key: ScheduleTabKey; label: string }[] = [
    { key: "sessions", label: t("tabs.sessions") },
    { key: "rooms", label: t("tabs.rooms") },
    { key: "shifts", label: t("tabs.shifts") },
    { key: "weekly", label: t("tabs.weekly") },
  ];

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2">
          <CalendarDays className="h-6 w-6 text-primary" aria-hidden="true" />
          <h1 className="text-2xl font-semibold tracking-tight">{t("page.title")}</h1>
        </div>
        <p className="mt-1 text-sm text-muted-foreground">{t("page.subtitle")}</p>
      </div>

      {/* 4 分頁切換列 */}
      <div
        role="tablist"
        aria-label={t("page.title")}
        className="flex flex-wrap gap-2 border-b border-border pb-2"
      >
        {tabs.map((tab) => {
          const isSelected = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              aria-selected={isSelected}
              onClick={() => setActiveTab(tab.key)}
              className={`rounded-md px-3.5 py-1.5 text-sm font-medium transition-colors ${
                isSelected
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:bg-secondary hover:text-foreground"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {activeTab === "sessions" && <SessionsTab />}
      {activeTab === "rooms" && <RoomsTab />}
      {activeTab === "shifts" && <ShiftTemplatesTab />}
      {activeTab === "weekly" && <WeeklyTemplatesTab />}
    </div>
  );
}
