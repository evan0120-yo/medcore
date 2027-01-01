import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ClinicalBackgroundPanel } from "@/features/patients/components/ClinicalBackgroundPanel";
import { PatientsPage } from "@/features/patients/pages/PatientsPage";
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

function buildFieldSettingsPayload(overrides?: {
  notesVisible?: boolean;
  emergencyRequired?: boolean;
}) {
  return {
    lockedClinicFields: ["name", "address", "phone", "defaultLocale"],
    lockedStaffFields: ["displayName", "email", "roles"],
    lockedPatientFields: ["name", "gender", "birthDate"],
    clinicFields: [],
    staffFields: [],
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
        fieldKey: "identity_document",
        isVisible: true,
        isRequired: false,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
      {
        scope: "PATIENT",
        fieldKey: "emergency_contact",
        isVisible: true,
        isRequired: overrides?.emergencyRequired ?? false,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
      {
        scope: "PATIENT",
        fieldKey: "notes",
        isVisible: overrides?.notesVisible ?? true,
        isRequired: false,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
    ],
  };
}

describe("PatientsPage 與 ClinicalBackgroundPanel 動態欄位、E1/E2 防重檔、防窺 ⚠️ 與他院用藥", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  // 測試原因／保護點：驗證病人列表嚴守防窺（未點 ⚠️ 前絕不呈現 Penicillin 或懷孕明文、點擊始展開抽屜）且全頁絕不出現任何刪除病人按鈕（TC-005、TC-023）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §測試與驗收條件 #3
  it("防窺 ⚠️ 未點擊前不曝光過敏與懷孕明文、點擊展開抽屜且全頁無刪除按鈕", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();
    const patientId = "00000000-0000-0000-0000-000000000104";

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "00000000-0000-0000-0000-000000000030",
            accountScope: "CLINIC",
            clinicId: "00000000-0000-0000-0000-000000000001",
            clinicName: "仁愛家醫診所",
            email: "nurse@medhub.local",
            displayName: "林護理師",
            roles: ["NURSE"],
            permissions: [
              "PATIENT_READ",
              "CLINICAL_BACKGROUND_EDIT",
              "ALLERGY_READ",
              "ALLERGY_EDIT",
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
      if (url.includes(`/api/v1/patients/${patientId}/allergies`)) {
        return new Response(
          JSON.stringify({
            patientId,
            allergyStatus: "HAS_ALLERGY",
            majorClinicalNotes: "懷孕 12 週，處方用藥須注意妊娠分級",
            hasClinicalAlert: true,
            activeItems: [
              {
                id: "00000000-0000-0000-0000-000000000201",
                substance: "Penicillin",
                category: "MEDICATION",
                reaction: "全身蕁麻疹",
                severity: "SEVERE",
                note: null,
                status: "ACTIVE",
                createdByName: "陳醫師",
                createdAt: "2027-01-01T00:00:00Z",
                removedByName: null,
                removedAt: null,
                removalReason: null,
                updatedAt: "2027-01-01T00:00:00Z",
              },
            ],
            removedItems: [],
            logs: [],
            updatedByName: "陳醫師",
            updatedAt: "2027-01-01T00:00:00Z",
            canEdit: true,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/patients")) {
        return new Response(
          JSON.stringify({
            items: [
              {
                id: patientId,
                chartNo: "P000004",
                name: "陳小美",
                gender: "FEMALE",
                birthDate: "1992-08-20",
                phone: "0912345678",
                idType: "NONE",
                idNumber: null,
                hasClinicalAlert: true,
                allergyStatus: "HAS_ALLERGY",
                updatedAt: "2027-01-01T00:00:00Z",
              },
            ],
            total: 1,
            page: 1,
            pageSize: 20,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    renderWithProviders(<PatientsPage />);

    expect(await screen.findByText("陳小美")).toBeInTheDocument();
    // 嚴守防窺：未點擊 ⚠️ 前畫面絕不可出現過敏原與懷孕文字
    expect(screen.queryByText(/Penicillin/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/懷孕/)).not.toBeInTheDocument();
    // 嚴禁任何刪除病人按鈕（《醫療法》第 70 條）
    expect(screen.queryByRole("button", { name: /刪除/ })).not.toBeInTheDocument();

    // 主動點擊 ⚠️ 按鈕後始展開明細
    await user.click(screen.getByTestId(`allergy-badge-${patientId}`));
    const drawer = await screen.findByTestId("allergy-drawer");
    expect(await within(drawer).findByDisplayValue("Penicillin")).toBeInTheDocument();
    expect(within(drawer).getByDisplayValue(/懷孕 12 週/)).toBeInTheDocument();
  });

  // 測試原因／保護點：驗證動態欄位隱藏「病人備註」與「緊急聯絡人」必填攔截（TC-015），以及 E1 重複證件硬阻擋原病人卡片與 E2 無證件二次確認送出 confirmDuplicate=true（TC-011/TC-012）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §測試與驗收條件 #3
  it("動態隱藏與必填驗證、E1 硬阻擋引導原病人與 E2 軟警示二次確認建檔", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();
    const postPayloads: Array<Record<string, unknown>> = [];

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            id: "00000000-0000-0000-0000-000000000040",
            accountScope: "CLINIC",
            clinicId: "00000000-0000-0000-0000-000000000001",
            clinicName: "仁愛家醫診所",
            email: "reception@medhub.local",
            displayName: "林櫃檯",
            roles: ["RECEPTIONIST"],
            permissions: ["PATIENT_READ", "PATIENT_MANAGE"],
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
      if (url.includes("/api/v1/clinic/field-settings")) {
        return new Response(
          JSON.stringify(
            buildFieldSettingsPayload({ notesVisible: false, emergencyRequired: true }),
          ),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/patients") && init?.method === "POST") {
        const body = JSON.parse(String(init.body ?? "{}")) as Record<string, unknown>;
        postPayloads.push(body);
        if (body.idNumber === "A123456789") {
          return new Response(
            JSON.stringify({
              code: "PATIENT_DUPLICATE_DOCUMENT",
              messageKey: "errors.patient.duplicateDocument",
              details: {
                existingPatient: {
                  id: "00000000-0000-0000-0000-000000000101",
                  chartNo: "P000001",
                  name: "林志明",
                  birthDate: "1985-03-15",
                  phone: "0911111111",
                },
              },
              traceId: "req_e1",
            }),
            { status: 409, headers: { "Content-Type": "application/json" } },
          );
        }
        if (body.idType === "NONE" && !body.confirmDuplicate) {
          return new Response(
            JSON.stringify({
              code: "PATIENT_POTENTIAL_DUPLICATE",
              messageKey: "errors.patient.potentialDuplicate",
              details: {
                matchReasons: ["NAME_AND_BIRTH_DATE"],
                candidates: [
                  {
                    id: "00000000-0000-0000-0000-000000000102",
                    chartNo: "P000002",
                    name: "王小明",
                    birthDate: "1990-05-01",
                    phone: "0922222222",
                  },
                ],
              },
              traceId: "req_e2",
            }),
            { status: 409, headers: { "Content-Type": "application/json" } },
          );
        }
        return new Response(
          JSON.stringify({
            id: "00000000-0000-0000-0000-000000000199",
            chartNo: "P000005",
            name: body.name,
            gender: body.gender,
            birthDate: body.birthDate,
            phone: body.phone,
            address: body.address,
            idType: body.idType,
            idNumber: body.idNumber,
            emergencyContactName: body.emergencyContactName,
            emergencyContactRelation: body.emergencyContactRelation,
            emergencyContactPhone: body.emergencyContactPhone,
            notes: null,
            hasClinicalAlert: false,
            allergyStatus: "NOT_ASSESSED",
            canViewAllergies: false,
            canEditAllergies: false,
            canViewClinicalBackground: false,
            canEditClinicalBackground: false,
            fieldSettings: [],
            createdAt: "2027-01-01T00:00:00Z",
            updatedAt: "2027-01-01T00:00:00Z",
          }),
          { status: 201, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/v1/patients")) {
        return new Response(JSON.stringify({ items: [], total: 0, page: 1, pageSize: 20 }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    renderWithProviders(<PatientsPage />);

    await user.click(await screen.findByRole("button", { name: "新增初診病人" }));
    const dialog = await screen.findByRole("dialog");

    // 1. 病人備註已隱藏；未填緊急聯絡人直接送出被攔截（TC-015）
    expect(within(dialog).queryByLabelText(/病人備註/)).not.toBeInTheDocument();
    await user.type(within(dialog).getByLabelText(/病人姓名/), "王小明");
    await user.type(within(dialog).getByLabelText(/出生年月日/), "1990-05-01");
    await user.type(within(dialog).getByLabelText(/^聯絡電話/), "0988777666");
    await user.type(within(dialog).getByLabelText(/住址/), "台北市大安區忠孝東路 1 號");
    await user.click(within(dialog).getByRole("button", { name: "建立病人並配發病歷號" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("緊急聯絡人");

    // 補填緊急聯絡人後先測 E1 硬阻擋（TC-011）
    await user.type(within(dialog).getByLabelText("緊急聯絡人姓名"), "王大明");
    await user.type(within(dialog).getByLabelText("緊急聯絡人電話"), "0911222333");
    await user.type(within(dialog).getByLabelText(/證件號碼/), "A123456789");
    await user.click(within(dialog).getByRole("button", { name: "建立病人並配發病歷號" }));

    const e1Banner = await within(dialog).findByTestId("duplicate-e1-banner");
    expect(e1Banner).toHaveTextContent("P000001");
    expect(within(e1Banner).getByRole("button", { name: "一鍵選取原病人" })).toBeInTheDocument();

    // 改選暫無證件測 E2 軟警示與二次確認（TC-012）
    await user.selectOptions(within(dialog).getByLabelText(/證件類型/), "NONE");
    await user.click(within(dialog).getByRole("button", { name: "建立病人並配發病歷號" }));

    const e2Banner = await within(dialog).findByTestId("duplicate-e2-banner");
    expect(e2Banner).toHaveTextContent("P000002");
    await user.click(
      within(e2Banner).getByRole("button", { name: "確為不同人，確認建立新病歷號" }),
    );

    expect(await screen.findByTestId("patient-created-banner")).toHaveTextContent("P000005");
    expect(postPayloads.at(-1)?.confirmDuplicate).toBe(true);
  });

  // 測試原因／保護點：驗證初診健康背景面板可新增多家他院用藥並將既有他院用藥軟停用至歷史清單（不硬刪，對齊 02_01/D-02）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §測試與驗收條件 #3
  it("ClinicalBackgroundPanel 支援新增多家他院用藥與既有項目軟停用留痕", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();
    const patientId = "00000000-0000-0000-0000-000000000101";
    let savedPayload: Record<string, unknown> | null = null;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/clinical-background") && init?.method === "PUT") {
        savedPayload = JSON.parse(String(init.body ?? "{}")) as Record<string, unknown>;
        return new Response(
          JSON.stringify({
            patientId,
            pastMedicalHistory: savedPayload.pastMedicalHistory,
            surgicalHistory: savedPayload.surgicalHistory,
            familySocialHistory: savedPayload.familySocialHistory,
            specialNotes: savedPayload.specialNotes,
            externalMedications: [
              {
                id: "med-1",
                sourceInstitutionName: "台大醫院",
                medicationText: "Amlodipine 5mg",
                dosageNote: "每日一次",
                sourceType: "PATIENT_REPORTED",
                isActive: false,
                updatedByName: "林護理師",
                updatedAt: "2027-01-01T00:00:00Z",
              },
              {
                id: "med-2",
                sourceInstitutionName: "長庚紀念醫院",
                medicationText: "Metformin 500mg",
                dosageNote: "每日兩次飯後",
                sourceType: "PATIENT_REPORTED",
                isActive: true,
                updatedByName: "林護理師",
                updatedAt: "2027-01-01T00:00:00Z",
              },
            ],
            updatedByName: "林護理師",
            updatedAt: "2027-01-01T00:00:00Z",
            fieldSettings: [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(
        JSON.stringify({
          patientId,
          pastMedicalHistory: "高血壓",
          surgicalHistory: null,
          familySocialHistory: null,
          specialNotes: null,
          externalMedications: [
            {
              id: "med-1",
              sourceInstitutionName: "台大醫院",
              medicationText: "Amlodipine 5mg",
              dosageNote: "每日一次",
              sourceType: "PATIENT_REPORTED",
              isActive: true,
              updatedByName: "林護理師",
              updatedAt: "2027-01-01T00:00:00Z",
            },
          ],
          updatedByName: "林護理師",
          updatedAt: "2027-01-01T00:00:00Z",
          fieldSettings: [],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    });

    renderWithProviders(<ClinicalBackgroundPanel patientId={patientId} canEdit />);

    expect(await screen.findByDisplayValue("台大醫院")).toBeInTheDocument();

    // 新增第 2 家他院用藥
    await user.click(screen.getByRole("button", { name: "新增一筆他院用藥" }));
    const secondCard = await screen.findByTestId("external-med-active-1");
    await user.type(within(secondCard).getByLabelText(/他院名稱/), "長庚紀念醫院");
    await user.type(within(secondCard).getByLabelText(/藥名或外觀描述/), "Metformin 500mg");
    await user.type(within(secondCard).getByLabelText(/劑量與用法備註/), "每日兩次飯後");

    // 將原本第 1 筆標記停藥（軟停用留痕）
    const firstCard = screen.getByTestId("external-med-active-0");
    await user.click(within(firstCard).getByRole("button", { name: "標記停藥" }));
    expect(screen.getByText(/已停藥／歷史他院用藥紀錄（1 筆）/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "儲存初診健康背景" }));
    expect(
      await screen.findByText("初診健康背景與他院用藥已更新並保留異動紀錄。"),
    ).toBeInTheDocument();
    expect(savedPayload).toMatchObject({
      externalMedications: [
        expect.objectContaining({ id: "med-1", isActive: false }),
        expect.objectContaining({
          sourceInstitutionName: "長庚紀念醫院",
          medicationText: "Metformin 500mg",
          isActive: true,
        }),
      ],
    });
  });
});
