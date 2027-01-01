import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ClinicSettingsPage } from "@/features/clinic/pages/ClinicSettingsPage";
import { i18n } from "@/lib/i18n/i18n";

function buildClinicProfileResponse() {
  return {
    id: "00000000-0000-0000-0000-000000000001",
    name: "仁愛家醫診所",
    address: "台北市大安區仁愛路 100 號",
    phone: "02-2700-1000",
    defaultLocale: "zh-TW",
    responsibleDoctorName: "王明德",
    institutionCode: "3501010001",
    specialty: "家醫科",
    practiceLicenseNumber: "北市衛醫字第1140001號",
    fieldSettings: [
      {
        scope: "CLINIC",
        fieldKey: "responsible_doctor_name",
        isVisible: true,
        isRequired: false,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
      {
        scope: "CLINIC",
        fieldKey: "institution_code",
        isVisible: true,
        isRequired: false,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
      {
        scope: "CLINIC",
        fieldKey: "specialty",
        isVisible: true,
        isRequired: true,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
      {
        scope: "CLINIC",
        fieldKey: "practice_license_number",
        isVisible: true,
        isRequired: false,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
    ],
    updatedAt: "2026-12-25T00:00:00Z",
  };
}

function buildFieldSettingsResponse() {
  return {
    lockedClinicFields: ["name", "address", "phone", "defaultLocale"],
    lockedStaffFields: ["displayName", "email", "roles"],
    lockedPatientFields: ["name", "gender", "birthDate"],
    clinicFields: buildClinicProfileResponse().fieldSettings,
    staffFields: [
      {
        scope: "STAFF",
        fieldKey: "medical_license_number",
        isVisible: true,
        isRequired: false,
        requiredRoles: ["DOCTOR"],
        requiredMode: "BY_ROLE",
      },
      {
        scope: "STAFF",
        fieldKey: "controlled_drug_license_number",
        isVisible: true,
        isRequired: false,
        requiredRoles: [],
        requiredMode: "ALWAYS_OPTIONAL",
      },
    ],
    patientFields: [
      {
        scope: "PATIENT",
        fieldKey: "phone",
        isVisible: true,
        isRequired: true,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
      {
        scope: "PATIENT",
        fieldKey: "address",
        isVisible: true,
        isRequired: true,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
      {
        scope: "PATIENT",
        fieldKey: "notes",
        isVisible: true,
        isRequired: false,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
    ],
  };
}

function renderClinicSettingsPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <ClinicSettingsPage />
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

describe("ClinicSettingsPage 權限分頁顯隱、隱藏自動清必填與 E3/E4／02_01 政策驗證", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  // 測試原因／保護點：確保診所管理員（Admin）開啟 /clinic/settings 時僅能唯讀檢視診所基本資料，且完全看不到表單欄位規則與高權限政策開關分頁，防止前端外洩或誤導操作（TC-006）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §前端目錄結構、§測試與驗收條件 #3
  it("Admin 僅見唯讀診所基本資料且看不到欄位規則與高權限政策分頁", async () => {
    await i18n.changeLanguage("zh-TW");
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "00000000-0000-0000-0000-000000000020",
            accountScope: "CLINIC",
            clinicId: "00000000-0000-0000-0000-000000000001",
            clinicName: "仁愛家醫診所",
            email: "admin@clinic.tw",
            displayName: "林主管",
            roles: ["ADMIN"],
            permissions: ["CLINIC_PROFILE_READ", "STAFF_MANAGE_GENERAL", "AUDIT_READ_STAFF"],
            mustChangePassword: false,
            preferredLocale: "zh-TW",
            clinicDefaultLocale: "zh-TW",
            effectiveLocale: "zh-TW",
            hasBoundBadge: false,
            badgeDisplayHint: null,
            isUsingRescueChannel: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify(buildClinicProfileResponse()), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    renderClinicSettingsPage();

    expect(await screen.findByDisplayValue("仁愛家醫診所")).toBeDisabled();
    expect(screen.getByText("唯讀")).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "表單欄位規則" })).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "高權限政策開關" })).not.toBeInTheDocument();
  });

  // 測試原因／保護點：驗證負責人可切換全部 3 個分頁、將欄位設為隱藏時前端即時自動清除必填設定（D-05/TC-007），且高權限政策觸發 E4 錯誤時正確轉譯為繁中友善提示。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §API #4、§API #6、§測試與驗收條件 #3
  it("負責人可見 3 分頁、隱藏欄位自動清必填並正確顯示 E4 防鎖死錯誤訊息", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "00000000-0000-0000-0000-000000000010",
            accountScope: "CLINIC",
            clinicId: "00000000-0000-0000-0000-000000000001",
            clinicName: "仁愛家醫診所",
            email: "owner@clinic.tw",
            displayName: "王院長",
            roles: ["CLINIC_OWNER"],
            permissions: [
              "CLINIC_PROFILE_READ",
              "CLINIC_PROFILE_MANAGE",
              "CLINIC_POLICY_MANAGE",
              "STAFF_MANAGE_ALL",
              "AUDIT_READ_ALL",
            ],
            mustChangePassword: false,
            preferredLocale: "zh-TW",
            clinicDefaultLocale: "zh-TW",
            effectiveLocale: "zh-TW",
            hasBoundBadge: false,
            badgeDisplayHint: null,
            isUsingRescueChannel: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/clinic/profile")) {
        return new Response(JSON.stringify(buildClinicProfileResponse()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/clinic/field-settings")) {
        return new Response(JSON.stringify(buildFieldSettingsResponse()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/clinic/policies") && init?.method === "PATCH") {
        return new Response(
          JSON.stringify({
            code: "OWNER_BADGE_REQUIRED_BEFORE_DISABLE_PASSWORD",
            messageKey: "errors.clinic.ownerBadgeRequiredBeforeDisablePassword",
            details: null,
            traceId: "req_test_e4",
          }),
          { status: 400, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/clinic/policies")) {
        return new Response(
          JSON.stringify({
            allowPasswordLogin: true,
            allowBadgeLogin: true,
            outpatientWorkflowMode: "STRICT_SEPARATED",
            allowDoctorEditVitalSigns: false,
            activeOwnerCount: 1,
            activeBadgedOwnerCount: 0,
            updatedAt: "2026-12-25T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    renderClinicSettingsPage();

    // 1. 切至表單欄位規則分頁：診療科別原本為顯示＋必填，取消顯示後必填立即清為未勾選且鎖定
    await user.click(await screen.findByRole("tab", { name: "表單欄位規則" }));
    const specialtyVisible = await screen.findByLabelText("診療科別 表單顯示");
    const specialtyRequired = screen.getByLabelText("診療科別 必填規則");
    expect(specialtyVisible).toBeChecked();
    expect(specialtyRequired).toBeChecked();

    await user.click(specialtyVisible);
    expect(specialtyVisible).not.toBeChecked();
    expect(specialtyRequired).not.toBeChecked();
    expect(specialtyRequired).toBeDisabled();

    // 2. 切至高權限政策開關分頁：關閉帳密並送出，顯示 E4 本地化防鎖死提示
    await user.click(screen.getByRole("tab", { name: "高權限政策開關" }));
    const allowPwdCheckbox = await screen.findByLabelText("允許帳號密碼登入");
    await user.click(allowPwdCheckbox);
    await user.click(screen.getByRole("button", { name: "儲存" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "關閉帳號密碼登入前，必須至少有 1 位啟用中之診所負責人已綁定員工卡（E4）。",
    );
  });

  // 測試原因／保護點：驗證 02_01 病人核心 3 欄鎖定徽章、病人預置欄位切隱藏自動清必填（TC-001/TC-007）與門診狀態機模式／Vital Signs 覆寫政策送出（TC-003/TC-004）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §測試與驗收條件 #3
  it("負責人可見病人核心 3 欄鎖定、病人欄位隱藏自動清必填並可切換門診與 Vital Signs 政策", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();
    let capturedPoliciesPayload: Record<string, unknown> | null = null;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "00000000-0000-0000-0000-000000000010",
            accountScope: "CLINIC",
            clinicId: "00000000-0000-0000-0000-000000000001",
            clinicName: "仁愛家醫診所",
            email: "owner@clinic.tw",
            displayName: "王院長",
            roles: ["CLINIC_OWNER"],
            permissions: ["CLINIC_PROFILE_READ", "CLINIC_PROFILE_MANAGE", "CLINIC_POLICY_MANAGE"],
            mustChangePassword: false,
            preferredLocale: "zh-TW",
            clinicDefaultLocale: "zh-TW",
            effectiveLocale: "zh-TW",
            hasBoundBadge: true,
            badgeDisplayHint: "****0001",
            isUsingRescueChannel: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/clinic/profile")) {
        return new Response(JSON.stringify(buildClinicProfileResponse()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/clinic/field-settings")) {
        return new Response(JSON.stringify(buildFieldSettingsResponse()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/clinic/policies") && init?.method === "PATCH") {
        capturedPoliciesPayload = JSON.parse(String(init.body ?? "{}")) as Record<string, unknown>;
        return new Response(
          JSON.stringify({
            allowPasswordLogin: true,
            allowBadgeLogin: true,
            outpatientWorkflowMode: capturedPoliciesPayload.outpatientWorkflowMode,
            allowDoctorEditVitalSigns: capturedPoliciesPayload.allowDoctorEditVitalSigns,
            activeOwnerCount: 1,
            activeBadgedOwnerCount: 1,
            updatedAt: "2027-01-01T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/clinic/policies")) {
        return new Response(
          JSON.stringify({
            allowPasswordLogin: true,
            allowBadgeLogin: true,
            outpatientWorkflowMode: "STRICT_SEPARATED",
            allowDoctorEditVitalSigns: false,
            activeOwnerCount: 1,
            activeBadgedOwnerCount: 1,
            updatedAt: "2027-01-01T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    renderClinicSettingsPage();

    // 1. 驗證病人核心 3 欄鎖定徽章與病人備註隱藏連動關閉必填
    await user.click(await screen.findByRole("tab", { name: "表單欄位規則" }));
    const lockedBox = await screen.findByTestId("locked-patient-fields");
    expect(lockedBox).toHaveTextContent("病人姓名");
    expect(lockedBox).toHaveTextContent("病人性別");
    expect(lockedBox).toHaveTextContent("出生年月日");

    const notesRequired = screen.getByTestId("field-patient-notes-required");
    const notesVisible = screen.getByTestId("field-patient-notes-visible");
    await user.click(notesRequired);
    expect(notesRequired).toBeChecked();
    await user.click(notesVisible);
    expect(notesVisible).not.toBeChecked();
    expect(notesRequired).not.toBeChecked();
    expect(notesRequired).toBeDisabled();

    // 2. 驗證門診狀態機模式與 Vital Signs 覆寫政策開關切換並送出
    await user.click(screen.getByRole("tab", { name: "高權限政策開關" }));
    const skipCheckinRadio = await screen.findByLabelText(/允許忽略報到直接看診/);
    const doctorEditVitalsCheckbox = screen.getByLabelText(
      "允許醫師不點「+」直接修改既有 Vital Signs 數值",
    );
    expect(doctorEditVitalsCheckbox).not.toBeChecked();

    await user.click(skipCheckinRadio);
    await user.click(doctorEditVitalsCheckbox);
    await user.click(screen.getByRole("button", { name: "儲存" }));

    expect(await screen.findByText("高權限政策已更新並寫入高敏感稽核紀錄。")).toBeInTheDocument();
    expect(capturedPoliciesPayload).toMatchObject({
      outpatientWorkflowMode: "ALLOW_SKIP_CHECKIN",
      allowDoctorEditVitalSigns: true,
    });
  });
});
