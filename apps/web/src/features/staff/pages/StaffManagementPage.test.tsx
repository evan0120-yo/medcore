import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { StaffManagementPage } from "@/features/staff/pages/StaffManagementPage";
import { i18n } from "@/lib/i18n/i18n";

function buildFieldSettings() {
  return {
    lockedClinicFields: ["name", "address", "phone", "defaultLocale"],
    lockedStaffFields: ["displayName", "email", "roles"],
    lockedPatientFields: ["name", "gender", "birthDate"],
    clinicFields: [],
    patientFields: [],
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
      {
        scope: "STAFF",
        fieldKey: "job_title",
        isVisible: true,
        isRequired: false,
        requiredRoles: [],
        requiredMode: "BOOLEAN",
      },
    ],
  };
}

function buildPermissionCatalog() {
  return {
    permissions: [
      {
        code: "CLINIC_PROFILE_READ",
        group: "CLINIC_ADMIN",
        implementedIn: "1.1",
        isOwnerRestricted: false,
        isStatutoryClinical: false,
        defaultRoles: ["CLINIC_OWNER", "ADMIN"],
      },
      {
        code: "PATIENT_READ",
        group: "REGISTRATION",
        implementedIn: "1.2",
        isOwnerRestricted: false,
        isStatutoryClinical: false,
        defaultRoles: ["CLINIC_OWNER", "ADMIN", "DOCTOR", "NURSE", "PHARMACIST", "RECEPTIONIST"],
      },
      {
        code: "ENCOUNTER_WRITE",
        group: "ENCOUNTER",
        implementedIn: "1.3",
        isOwnerRestricted: false,
        isStatutoryClinical: true,
        defaultRoles: ["DOCTOR"],
      },
    ],
    roleDefaults: {
      CLINIC_OWNER: ["CLINIC_PROFILE_READ", "PATIENT_READ"],
      ADMIN: ["CLINIC_PROFILE_READ", "PATIENT_READ"],
      DOCTOR: ["PATIENT_READ", "ENCOUNTER_WRITE"],
      NURSE: ["PATIENT_READ"],
      PHARMACIST: ["PATIENT_READ"],
      RECEPTIONIST: ["PATIENT_READ"],
    },
  };
}

function renderStaffPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <I18nextProvider i18n={i18n}>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <StaffManagementPage />
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
}

describe("StaffManagementPage 動態欄位、Hybrid RBAC ⚖️ 警示、E2 保護與員工卡流程", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  // 測試原因／保護點：驗證 Admin 開啟 /staff 看得到診所負責人列且呈現「負責人保護（唯讀）」徽章、完全隱藏對負責人的編輯／動卡／停用操作鈕（落實 E2）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §API #8、§測試與驗收條件 #3（對齊 01_03/D-10）
  it("Admin 看得到負責人列但隱藏所有管理按鈕並顯示唯讀保護徽章", async () => {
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
            permissions: ["CLINIC_PROFILE_READ", "STAFF_MANAGE_GENERAL"],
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
        return new Response(JSON.stringify(buildFieldSettings()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/staff/permission-catalog")) {
        return new Response(JSON.stringify(buildPermissionCatalog()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(
        JSON.stringify({
          items: [
            {
              id: "00000000-0000-0000-0000-000000000010",
              email: "owner@clinic.tw",
              displayName: "王院長",
              roles: ["CLINIC_OWNER", "DOCTOR"],
              isActive: true,
              isClinicOwner: true,
              canManage: false,
              hasPasswordSet: true,
              mustChangePassword: false,
              hasBoundBadge: true,
              badgeDisplayHint: "****0001",
              overrideCount: 0,
              jobTitle: "院長",
              employeeCode: "EMP-0001",
              phone: null,
              createdAt: "2026-12-24T00:00:00Z",
            },
            {
              id: "00000000-0000-0000-0000-000000000030",
              email: "desk@clinic.tw",
              displayName: "吳櫃檯",
              roles: ["RECEPTIONIST"],
              isActive: true,
              isClinicOwner: false,
              canManage: true,
              hasPasswordSet: true,
              mustChangePassword: false,
              hasBoundBadge: false,
              badgeDisplayHint: null,
              overrideCount: 0,
              jobTitle: "櫃檯",
              employeeCode: "EMP-0006",
              phone: null,
              createdAt: "2026-12-24T00:00:00Z",
            },
          ],
          total: 2,
          page: 1,
          pageSize: 20,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    });

    renderStaffPage();

    const ownerCell = await screen.findByText("王院長");
    const ownerRow = ownerCell.closest("tr");
    if (!ownerRow) {
      throw new Error("Expected owner row in table");
    }
    expect(within(ownerRow).getByText("負責人保護（唯讀）")).toBeInTheDocument();
    expect(within(ownerRow).queryByRole("button", { name: "編輯" })).not.toBeInTheDocument();

    const deskRow = screen.getByText("吳櫃檯").closest("tr");
    if (!deskRow) {
      throw new Error("Expected desk row in table");
    }
    expect(within(deskRow).getByRole("button", { name: "編輯" })).toBeInTheDocument();
  });

  // 測試原因／保護點：驗證負責人新建員工勾選「醫師」即刻觸發醫事執業執照必填、勾選 ⚖️ 法定醫事職責權限時必跳風險確認彈窗才轉為 GRANT，以及員工卡綁卡彈窗正確打通 PUT /badge。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §API #10、§API #15、§測試與驗收條件 #3（對齊 01_03/D-09、D-13）
  it("動態欄位依角色切換必填、Hybrid RBAC ⚖️ 法定權限跳出確認彈窗與員工卡綁定流程", async () => {
    await i18n.changeLanguage("zh-TW");
    const user = userEvent.setup();

    const mockFetch = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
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
            permissions: ["STAFF_MANAGE_ALL", "STAFF_MANAGE_GENERAL"],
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
      if (url.includes("/api/v1/clinic/field-settings")) {
        return new Response(JSON.stringify(buildFieldSettings()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/staff/permission-catalog")) {
        return new Response(JSON.stringify(buildPermissionCatalog()), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/badge") && init?.method === "PUT") {
        return new Response(
          JSON.stringify({
            id: "00000000-0000-0000-0000-000000000030",
            email: "desk@clinic.tw",
            displayName: "吳櫃檯",
            roles: ["RECEPTIONIST"],
            roleDefaultPermissions: ["PATIENT_READ"],
            permissionOverrides: [],
            effectivePermissions: ["PATIENT_READ"],
            medicalLicenseNumber: null,
            controlledDrugLicenseNumber: null,
            jobTitle: null,
            employeeCode: null,
            phone: null,
            notes: null,
            hasPasswordSet: true,
            mustChangePassword: false,
            hasBoundBadge: true,
            badgeDisplayHint: "****7777",
            isActive: true,
            isClinicOwner: false,
            canManage: true,
            canEditPermissions: true,
            createdAt: "2026-12-24T00:00:00Z",
            updatedAt: "2026-12-25T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(
        JSON.stringify({
          items: [
            {
              id: "00000000-0000-0000-0000-000000000030",
              email: "desk@clinic.tw",
              displayName: "吳櫃檯",
              roles: ["RECEPTIONIST"],
              isActive: true,
              isClinicOwner: false,
              canManage: true,
              hasPasswordSet: true,
              mustChangePassword: false,
              hasBoundBadge: false,
              badgeDisplayHint: null,
              overrideCount: 0,
              jobTitle: null,
              employeeCode: null,
              phone: null,
              createdAt: "2026-12-24T00:00:00Z",
            },
          ],
          total: 1,
          page: 1,
          pageSize: 20,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    });

    renderStaffPage();

    // 1. 打開新增員工表單：預設為櫃檯人員 → 執業執照非必填；嘗試授予 ENCOUNTER_WRITE 觸發 ⚖️ 確認彈窗
    const addBtn = await screen.findByRole("button", { name: "新增員工" });
    await user.click(addBtn);

    const licenseInput = await screen.findByLabelText(/醫事人員執業執照字號/);
    expect(licenseInput).not.toBeRequired();

    const encounterWriteCheckbox = screen.getByLabelText("撰寫與簽署門診病歷（法定醫師職責）");
    expect(encounterWriteCheckbox).not.toBeChecked();
    await user.click(encounterWriteCheckbox);

    // 應跳出 ⚖️ 法定醫事職責確認彈窗
    expect(await screen.findByText("法定醫事職責權限風險確認")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "我了解法規風險，確認授予" }));
    expect(encounterWriteCheckbox).toBeChecked();
    expect(screen.getByText("個人額外開啟 (GRANT)")).toBeInTheDocument();

    // 勾選「醫師」角色後，執業執照欄位立刻切換為 required
    const doctorCheckbox = screen.getByLabelText("醫師");
    await user.click(doctorCheckbox);
    expect(licenseInput).toBeRequired();

    await user.click(screen.getByRole("button", { name: "關閉" }));

    // 2. 開啟員工卡彈窗並送出綁卡（PUT /api/v1/staff/{id}/badge）
    await user.click(screen.getByRole("button", { name: "員工卡" }));
    const badgeInput = await screen.findByLabelText("感應刷入新員工卡號（至少 4 碼）");
    await user.type(badgeInput, "BADGE-7777");
    await user.click(screen.getByRole("button", { name: "確認綁定" }));

    expect(await screen.findByText("員工卡已完成綁定。")).toBeInTheDocument();
    expect(
      mockFetch.mock.calls.some(
        ([url, init]) =>
          String(url).includes("/api/v1/staff/00000000-0000-0000-0000-000000000030/badge") &&
          init?.method === "PUT",
      ),
    ).toBe(true);
  });
});
