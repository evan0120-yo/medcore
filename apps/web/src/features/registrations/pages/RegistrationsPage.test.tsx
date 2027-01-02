import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { RegistrationsPage } from "@/features/registrations/pages/RegistrationsPage";
import { i18n } from "@/lib/i18n/i18n";

function renderWithProviders(
  ui: React.ReactElement,
  initialEntries: string[] = ["/registrations"],
) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

const SESSION_1 = {
  id: "00000000-0000-0000-0000-000000000501",
  sessionDate: "2027-01-03",
  roomId: "00000000-0000-0000-0000-000000000101",
  roomNameSnapshot: "1 診",
  shiftTemplateId: null,
  shiftNameSnapshot: "早診",
  startTime: "08:30",
  endTime: "12:00",
  startsAt: "2027-01-03T00:30:00Z",
  endsAt: "2027-01-03T04:00:00Z",
  practitionerId: "00000000-0000-0000-0000-000000000301",
  practitionerNameSnapshot: "王明德",
  practitionerRoleSnapshot: "DOCTOR",
  maxQuota: 1,
  nextSequenceNo: 1,
  status: "OPEN",
  notes: null,
  suspendedAt: null,
  suspendReason: null,
  activeCount: 1,
  remainingQuota: 0,
  isFull: true,
  pendingRescheduleCount: 0,
  inConsultationCount: 0,
  completedCount: 0,
};

const PATIENT_A = {
  id: "00000000-0000-0000-0000-000000000401",
  chartNo: "P000001",
  name: "王小明",
  gender: "MALE",
  birthDate: "1990-05-15",
  phone: "0912-345-678",
  idType: "NATIONAL_ID",
  idNumberMasked: "A123****89",
  allergyStatus: "HAS_ALLERGY",
  hasClinicalAlert: true,
  createdAt: "2027-01-01T00:00:00Z",
  updatedAt: "2027-01-01T00:00:00Z",
};

const REGISTRATION_1 = {
  id: "00000000-0000-0000-0000-000000000601",
  sessionId: SESSION_1.id,
  sessionDate: SESSION_1.sessionDate,
  roomId: SESSION_1.roomId,
  roomNameSnapshot: SESSION_1.roomNameSnapshot,
  shiftNameSnapshot: SESSION_1.shiftNameSnapshot,
  startTime: SESSION_1.startTime,
  endTime: SESSION_1.endTime,
  sessionStatus: "OPEN",
  sessionSuspendReason: null,
  patientId: PATIENT_A.id,
  patientChartNo: PATIENT_A.chartNo,
  patientName: PATIENT_A.name,
  patientGender: PATIENT_A.gender,
  patientBirthDate: PATIENT_A.birthDate,
  patientPhone: PATIENT_A.phone,
  patientAllergyStatus: "HAS_ALLERGY",
  hasClinicalAlert: true,
  sequenceNo: 1,
  queueRank: 1000,
  registrationType: "APPOINTMENT",
  status: "BOOKED",
  visitType: "FIRST_VISIT",
  appointmentTime: "09:30",
  isOverbooked: false,
  notes: null,
  effectivePractitionerId: SESSION_1.practitionerId,
  effectivePractitionerName: SESSION_1.practitionerNameSnapshot,
  effectivePractitionerRole: "DOCTOR",
  practitionerLocked: false,
  checkedInAt: null,
  suspendedAt: null,
  cancelledAt: null,
  cancelReason: null,
  createdAt: "2027-01-02T00:00:00Z",
  updatedAt: "2027-01-02T00:00:00Z",
};

describe("RegistrationsPage 雙軌掛號、額滿加號確認與臨床背景防窺顯隱", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  // 測試原因／保護點（TC-035、TC-037、TC-044）：驗證現場掛號自動隱藏預約時間欄、滿額遇 409 時跳出二次確認加號並重送 allowOverbook=true，且列表絕不洩露過敏藥物明文。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-08、T-10
  it("支援雙軌切換、滿額 409 二次確認加號與列表防窺", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();
    let createCallCount = 0;
    const captured: { payload: Record<string, unknown> | null } = { payload: null };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.includes("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "00000000-0000-0000-0000-000000000901",
            accountScope: "CLINIC",
            clinicId: "00000000-0000-0000-0000-000000000001",
            email: "reception@medhub.local",
            displayName: "林櫃檯",
            roles: ["RECEPTIONIST"],
            permissions: ["PATIENT_READ", "PATIENT_MANAGE", "REGISTRATION_MANAGE"],
            mustChangePassword: false,
            locale: "zh-TW",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/clinic/field-settings")) {
        return new Response(JSON.stringify({ patientFields: [], staffFields: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/registrations/sessions")) {
        return new Response(JSON.stringify({ items: [SESSION_1] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/patients")) {
        return new Response(
          JSON.stringify({ items: [PATIENT_A], total: 1, page: 1, pageSize: 8 }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/registrations") && method === "POST") {
        createCallCount += 1;
        captured.payload = JSON.parse(String(init?.body ?? "{}")) as Record<string, unknown>;
        if (!captured.payload.allowOverbook) {
          return new Response(
            JSON.stringify({
              code: "REGISTRATION_SESSION_FULL",
              messageKey: "errors.registration.sessionFull",
              details: { activeCount: 1, maxQuota: 1 },
              traceId: "trace-1",
            }),
            { status: 409, headers: { "Content-Type": "application/json" } },
          );
        }
        return new Response(
          JSON.stringify({
            ...REGISTRATION_1,
            id: "00000000-0000-0000-0000-000000000602",
            sequenceNo: 2,
            registrationType: "WALK_IN",
            status: "CHECKED_IN",
            appointmentTime: null,
            isOverbooked: true,
          }),
          { status: 201, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({ items: [REGISTRATION_1] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    renderWithProviders(<RegistrationsPage />);

    // 1. 診次卡片與病患候選渲染
    expect(
      await screen.findByTestId(`registration-session-card-${SESSION_1.id}`),
    ).toBeInTheDocument();
    const pickPatientBtn = await screen.findByTestId("registration-pick-patient-P000001");
    await user.click(pickPatientBtn);

    // 2. 切為現場掛號 -> 隱藏精確預約時間欄、顯示現場提示（TC-044）
    await user.click(screen.getByTestId("registration-type-walk-in"));
    expect(screen.queryByTestId("registration-appointment-time")).not.toBeInTheDocument();
    expect(screen.getByTestId("registration-walk-in-time-hint")).toBeInTheDocument();

    // 3. 首次提交觸發 409 滿額 -> 顯示二次確認加號提示，點擊確認後帶 allowOverbook=true 成功（TC-037）
    await user.click(screen.getByTestId("registration-create-submit"));
    expect(await screen.findByTestId("registration-overbook-prompt")).toBeInTheDocument();
    expect(createCallCount).toBe(1);

    await user.click(screen.getByTestId("registration-overbook-confirm"));
    await waitFor(() => {
      expect(createCallCount).toBe(2);
    });
    expect(captured.payload?.allowOverbook).toBe(true);
    expect(captured.payload?.registrationType).toBe("WALK_IN");
    expect(captured.payload?.appointmentTime).toBeNull();
    expect(await screen.findByTestId("registrations-notice")).toHaveTextContent("#2");

    // 4. 列表僅呈現防窺警示徽章，絕不出現過敏原明文
    expect(screen.queryByText(/Penicillin/i)).not.toBeInTheDocument();
  });

  // 測試原因／保護點（TC-017）：驗證掛號明細抽屜依後端回傳之 canViewClinicalBackground 動態決定是否渲染 ClinicalBackgroundPanel，無權限櫃檯不呼叫臨床背景 API 且清楚提示。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-08、T-10
  it("掛號明細抽屜依權限旗標阻擋未授權角色存取初診健康背景（TC-017）", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();
    let clinicalBgFetched = false;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/clinical-background")) {
        clinicalBgFetched = true;
      }
      if (url.includes("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "00000000-0000-0000-0000-000000000902",
            accountScope: "CLINIC",
            clinicId: "00000000-0000-0000-0000-000000000001",
            email: "nurse@medhub.local",
            displayName: "張護理",
            roles: ["NURSE"],
            permissions: ["PATIENT_READ", "QUEUE_MANAGE"],
            mustChangePassword: false,
            locale: "zh-TW",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/registrations/sessions")) {
        return new Response(JSON.stringify({ items: [SESSION_1] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes(`/api/v1/registrations/${REGISTRATION_1.id}`)) {
        return new Response(
          JSON.stringify({
            item: REGISTRATION_1,
            rescheduleLogs: [],
            canManageRegistration: false,
            canViewClinicalBackground: false,
            canEditClinicalBackground: false,
            canViewAllergies: false,
            canEditAllergies: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({ items: [REGISTRATION_1] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    renderWithProviders(<RegistrationsPage />);

    // 護理師僅具 QUEUE_MANAGE -> 隱藏建立掛號卡並顯示唯讀提示
    expect(await screen.findByTestId("registrations-readonly-banner")).toBeInTheDocument();
    expect(screen.queryByTestId("create-registration-card")).not.toBeInTheDocument();

    // 開啟掛號明細抽屜 -> 不觸發 clinical-background API 並顯示無權限提示
    await user.click(await screen.findByTestId(`registration-detail-btn-${REGISTRATION_1.id}`));
    expect(await screen.findByTestId("registration-detail-drawer")).toBeInTheDocument();
    expect(
      await screen.findByTestId("registration-clinical-background-denied"),
    ).toBeInTheDocument();
    expect(clinicalBgFetched).toBe(false);
  });
});
