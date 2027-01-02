import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ScheduleManagementPage } from "@/features/schedule/pages/ScheduleManagementPage";
import { isValidTimeRange, timeRangesOverlap } from "@/features/schedule/utils/schedule-time";
import { i18n } from "@/lib/i18n/i18n";

function renderWithProviders(ui: React.ReactElement) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>{ui}</MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

const MOCK_ROOMS = [
  {
    id: "00000000-0000-0000-0000-000000000101",
    name: "1 診",
    roomCode: "R01",
    description: "問診室",
    sortOrder: 10,
    isActive: true,
    createdAt: "2027-01-01T00:00:00Z",
    updatedAt: "2027-01-01T00:00:00Z",
  },
  {
    id: "00000000-0000-0000-0000-000000000102",
    name: "2 診",
    roomCode: "R02",
    description: "治療室",
    sortOrder: 20,
    isActive: false,
    createdAt: "2027-01-01T00:00:00Z",
    updatedAt: "2027-01-01T00:00:00Z",
  },
];

const MOCK_SHIFTS = [
  {
    id: "00000000-0000-0000-0000-000000000201",
    code: "MORNING",
    name: "早診",
    startTime: "08:30",
    endTime: "12:00",
    overlapPriority: 1,
    sortOrder: 10,
    isActive: true,
    createdAt: "2027-01-01T00:00:00Z",
    updatedAt: "2027-01-01T00:00:00Z",
  },
  {
    id: "00000000-0000-0000-0000-000000000202",
    code: "AFTERNOON",
    name: "午診",
    startTime: "14:00",
    endTime: "17:30",
    overlapPriority: 1,
    sortOrder: 20,
    isActive: true,
    createdAt: "2027-01-01T00:00:00Z",
    updatedAt: "2027-01-01T00:00:00Z",
  },
];

const MOCK_PRACTITIONERS = [
  {
    id: "00000000-0000-0000-0000-000000000301",
    displayName: "王明德",
    primaryRole: "DOCTOR",
    roles: ["CLINIC_OWNER", "DOCTOR"],
    jobTitle: "院長",
  },
];

describe("ScheduleManagementPage 與動態班別交錯優先序／診間軟停用／跨診間軟提醒", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  // 測試原因／保護點（02_02/D-03、D-09）：保護前端半開區間交錯偵測與時間倒掛驗證，確保緊鄰 12:00 接 12:00 不算交錯、11:45–15:00 與 08:30–12:00 確實判為交錯。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §關鍵流程與狀態機 #2
  it("前端半開區間交錯判定與當日時間區間檢查正確", () => {
    expect(isValidTimeRange("08:30", "12:00")).toBe(true);
    expect(isValidTimeRange("12:00", "08:30")).toBe(false);
    expect(isValidTimeRange("12:00", "12:00")).toBe(false);
    expect(timeRangesOverlap("08:30", "12:00", "12:00", "15:00")).toBe(false);
    expect(timeRangesOverlap("08:30", "12:00", "11:45", "15:00")).toBe(true);
  });

  // 測試原因／保護點（TC-026、02_02/D-03）：驗證動態班別分頁僅在偵測到時間交錯時才顯示「交錯派單優先序（預設較高值 2）」與右側黃色說明小框框；緊鄰 12:00 接 12:00 絕不顯示，且嚴禁任何硬刪除按鈕。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §開發與自測追蹤清單 T-10、T-11
  it("班別交錯時即時顯示優先序（預設後班 2）與右側黃色說明框，緊鄰不顯示且無刪除鈕", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/v1/schedule/rooms")) {
        return new Response(JSON.stringify({ items: MOCK_ROOMS }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/schedule/shift-templates")) {
        return new Response(
          JSON.stringify({ items: MOCK_SHIFTS, hasOverlaps: false, overlapGroups: [] }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/schedule/practitioners")) {
        return new Response(JSON.stringify({ items: MOCK_PRACTITIONERS }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ items: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    renderWithProviders(<ScheduleManagementPage />);

    // 切至「動態班別時段」分頁
    await user.click(screen.getByRole("tab", { name: "動態班別時段" }));
    expect(await screen.findByText("早診")).toBeInTheDocument();

    // 預設表單時間 12:30–14:00（與早診 08:30–12:00、午診 14:00–17:30 皆不交錯）→ 不顯示優先序與黃框
    expect(screen.queryByTestId("shift-overlap-priority-callout")).not.toBeInTheDocument();

    // 改為緊鄰 12:00–14:00 → 仍不交錯，絕不顯示黃框
    fireEvent.change(screen.getByLabelText("開始時間"), { target: { value: "12:00" } });
    fireEvent.change(screen.getByLabelText("結束時間"), { target: { value: "14:00" } });
    expect(screen.queryByTestId("shift-overlap-priority-callout")).not.toBeInTheDocument();

    // 改為真正重疊 11:45–14:00（與早診 08:30–12:00 交錯）→ 立刻出現交錯優先序（預設 2）＋右側黃色提示框
    fireEvent.change(screen.getByLabelText("開始時間"), { target: { value: "11:45" } });
    expect(await screen.findByTestId("shift-overlap-priority-callout")).toBeInTheDocument();
    expect(screen.getByLabelText("交錯派單優先序")).toHaveValue(2);

    // 確認班別清單與診間清單皆嚴格無物理「刪除」按鈕（TC-034、D-02）
    expect(screen.queryByRole("button", { name: /刪除/ })).not.toBeInTheDocument();

    // 切至「診間維護」分頁：預設隱藏已停用之 2 診，勾選「顯示已停用項目」後出現
    await user.click(screen.getByRole("tab", { name: "診間維護" }));
    expect(await screen.findByText("1 診")).toBeInTheDocument();
    expect(screen.queryByText("2 診")).not.toBeInTheDocument();

    await user.click(screen.getByLabelText("顯示已停用項目"));
    expect(await screen.findByText("2 診")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /刪除/ })).not.toBeInTheDocument();
  });
});
