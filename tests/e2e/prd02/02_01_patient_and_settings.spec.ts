import { expect, type Page, test } from "@playwright/test";

const DEMO_PASSWORD = process.env.E2E_DEMO_PASSWORD ?? "MedHubDev123!";
const PLATFORM_EMAIL = process.env.E2E_PLATFORM_EMAIL ?? "platform@medhub.local";
const PLATFORM_PASSWORD = process.env.E2E_PLATFORM_PASSWORD ?? "MedHubPlatform123!";

async function loginAsClinicUser(page: Page, email: string, password = DEMO_PASSWORD) {
  await page.context().clearCookies();
  await page.goto("/login");
  await page.getByLabel("電子郵件").fill(email);
  await page.getByLabel("密碼").fill(password);
  await page.getByRole("button", { name: "登入", exact: true }).click();
  await page.waitForURL("**/dashboard");
}

async function loginAsPlatformAdmin(page: Page) {
  await page.context().clearCookies();
  await page.goto("/platform/login");
  await page.locator("#platform-login-email").fill(PLATFORM_EMAIL);
  await page.locator("#platform-login-password").fill(PLATFORM_PASSWORD);
  await page.getByRole("button", { name: /登入/ }).click();
  await page.waitForURL("**/platform");
}

async function apiJsonFromPage(
  page: Page,
  path: string,
  options: { method?: string; body?: unknown } = {},
): Promise<{ status: number; body: Record<string, unknown> | null }> {
  return page.evaluate(
    async ({ targetPath, method, payload }) => {
      const headers: Record<string, string> = { Accept: "application/json" };
      if (method !== "GET" && method !== "HEAD") {
        headers["X-Requested-With"] = "MedHub";
      }
      if (payload !== undefined) {
        headers["Content-Type"] = "application/json";
      }
      const res = await fetch(targetPath, {
        method,
        credentials: "include",
        headers,
        body: payload !== undefined ? JSON.stringify(payload) : undefined,
      });
      let parsed: Record<string, unknown> | null = null;
      try {
        parsed = (await res.json()) as Record<string, unknown>;
      } catch {
        parsed = null;
      }
      return { status: res.status, body: parsed };
    },
    { targetPath: path, method: options.method ?? "GET", payload: options.body },
  );
}

test.describe.serial("PRD 02_01：後台政策欄位擴充、病人主檔與初診臨床背景（18 條 TC 真實畫面全量自測）", () => {
  // 測試原因／保護點（TC-001）：確保病人法定核心 3 欄（姓名、性別、出生年月日）在後台永遠鎖定為必填、無關閉開關，且後端直打 API 亦拒絕修改。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-03、§T-12；測試案例.md TC-001
  test("TC-001：病人法定核心 3 欄永遠鎖定顯示且必填、後端拒絕異動", async ({ page }) => {
    await loginAsClinicUser(page, "owner.dr@medhub.local");
    await page.goto("/clinic/settings");
    await page.getByRole("tab", { name: "表單欄位規則" }).click();

    const lockedBox = page.getByTestId("locked-patient-fields");
    await expect(lockedBox).toContainText("病人姓名");
    await expect(lockedBox).toContainText("病人性別");
    await expect(lockedBox).toContainText("出生年月日");
    await expect(lockedBox.locator('input[type="checkbox"]')).toHaveCount(0);

    // 後端直打 API 嘗試關閉核心鎖定欄位 name，必須被拒絕回 400
    const res = await apiJsonFromPage(page, "/api/v1/clinic/field-settings", {
      method: "PUT",
      body: {
        items: [
          {
            scope: "PATIENT",
            fieldKey: "name",
            isVisible: false,
            isRequired: false,
            requiredRoles: [],
          },
        ],
      },
    });
    expect(res.status).toBe(400);
    expect(res.body?.code).toBe("FIELD_SETTING_RULE_VIOLATION");
  });

  // 測試原因／保護點（TC-002）：驗證負責人可調整病人 10 欄預置擴充欄位之顯示／必填設定、重整後完整保留並寫入安全稽核紀錄。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-03、§T-12；測試案例.md TC-002
  test("TC-002：負責人可調整病人預置欄位顯示／必填並重整持久化與寫入稽核", async ({ page }) => {
    await loginAsClinicUser(page, "owner.dr@medhub.local");
    await page.goto("/clinic/settings");
    await page.getByRole("tab", { name: "表單欄位規則" }).click();

    const phoneReq = page.getByTestId("field-patient-phone-required");
    const addressReq = page.getByTestId("field-patient-address-required");
    const notesVis = page.getByTestId("field-patient-notes-visible");
    const ecReq = page.getByTestId("field-patient-emergency_contact-required");
    const pmhReq = page.getByTestId("field-patient-past_medical_history-required");

    await expect(phoneReq).toBeChecked();
    await expect(addressReq).toBeChecked();

    await phoneReq.uncheck();
    await addressReq.uncheck();
    await notesVis.uncheck();
    await ecReq.check();
    await pmhReq.check();

    await page.getByRole("button", { name: "儲存" }).click();
    await expect(page.getByText("表單欄位規則已更新並記錄高敏感安全稽核。")).toBeVisible();

    await page.reload();
    await page.getByRole("tab", { name: "表單欄位規則" }).click();
    await expect(page.getByTestId("field-patient-phone-required")).not.toBeChecked();
    await expect(page.getByTestId("field-patient-address-required")).not.toBeChecked();
    await expect(page.getByTestId("field-patient-notes-visible")).not.toBeChecked();
    await expect(page.getByTestId("field-patient-emergency_contact-required")).toBeChecked();
    await expect(page.getByTestId("field-patient-past_medical_history-required")).toBeChecked();

    // 驗證安全稽核紀錄已留存
    await page.goto("/audit-logs");
    await page.locator("#audit-filter-event").selectOption("CLINIC_FIELD_SETTINGS_UPDATED");
    await page.getByRole("button", { name: /套用|篩選/ }).click();
    await expect(page.getByText("patientFields").first()).toBeVisible();

    // 還原預設設定供後續標準測試使用
    await page.goto("/clinic/settings");
    await page.getByRole("tab", { name: "表單欄位規則" }).click();
    await page.getByTestId("field-patient-phone-required").check();
    await page.getByTestId("field-patient-address-required").check();
    await page.getByTestId("field-patient-notes-visible").check();
    await page.getByTestId("field-patient-emergency_contact-required").uncheck();
    await page.getByTestId("field-patient-past_medical_history-required").uncheck();
    await page.getByRole("button", { name: "儲存" }).click();
    await expect(page.getByText("表單欄位規則已更新並記錄高敏感安全稽核。")).toBeVisible();
  });

  // 測試原因／保護點（TC-003）：驗證門診狀態機高權限政策預設為報到與看診嚴格分離、切換允許忽略報到後重整持久化並留存前後值稽核紀錄。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-04、§T-12；測試案例.md TC-003
  test("TC-003：門診狀態機模式預設嚴格分離、切換允許忽略報到後重整持久化並寫入稽核", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "owner.dr@medhub.local");
    await page.goto("/clinic/settings");
    await page.getByRole("tab", { name: "高權限政策開關" }).click();

    const strictRadio = page.locator('input[name="outpatientWorkflowMode"][value="STRICT_SEPARATED"]');
    const skipRadio = page.locator('input[name="outpatientWorkflowMode"][value="ALLOW_SKIP_CHECKIN"]');
    await expect(strictRadio).toBeChecked();

    await skipRadio.check();
    await page.getByRole("button", { name: "儲存" }).click();
    await expect(page.getByText("高權限政策已更新並寫入高敏感稽核紀錄。")).toBeVisible();

    await page.reload();
    await page.getByRole("tab", { name: "高權限政策開關" }).click();
    await expect(skipRadio).toBeChecked();

    await page.goto("/audit-logs");
    await page.locator("#audit-filter-event").selectOption("CLINIC_POLICY_UPDATED");
    await page.getByRole("button", { name: /套用|篩選/ }).click();
    await expect(page.getByText("ALLOW_SKIP_CHECKIN").first()).toBeVisible();
    await expect(page.getByText("STRICT_SEPARATED").first()).toBeVisible();
  });

  // 測試原因／保護點（TC-004）：驗證醫師不點「+」直接修改既有 Vital Signs 開關預設關閉、切換開啟後重整維持並寫入稽核紀錄。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-04、§T-12；測試案例.md TC-004
  test("TC-004：醫師直接修改既有 Vital Signs 政策開關預設關閉、切換開啟後重整保留並留稽核", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "owner.dr@medhub.local");
    await page.goto("/clinic/settings");
    await page.getByRole("tab", { name: "高權限政策開關" }).click();

    const vitalsToggle = page.getByLabel("允許醫師不點「+」直接修改既有 Vital Signs 數值");
    await expect(vitalsToggle).not.toBeChecked();

    await vitalsToggle.check();
    await page.getByRole("button", { name: "儲存" }).click();
    await expect(page.getByText("高權限政策已更新並寫入高敏感稽核紀錄。")).toBeVisible();

    await page.reload();
    await page.getByRole("tab", { name: "高權限政策開關" }).click();
    await expect(vitalsToggle).toBeChecked();

    // 還原預設政策並驗證稽核有留存 allowDoctorEditVitalSigns
    await page.locator('input[name="outpatientWorkflowMode"][value="STRICT_SEPARATED"]').check();
    await vitalsToggle.uncheck();
    await page.getByRole("button", { name: "儲存" }).click();
    await expect(page.getByText("高權限政策已更新並寫入高敏感稽核紀錄。")).toBeVisible();

    await page.goto("/audit-logs");
    await page.locator("#audit-filter-event").selectOption("CLINIC_POLICY_UPDATED");
    await page.getByRole("button", { name: /套用|篩選/ }).click();
    await expect(page.getByText("allowDoctorEditVitalSigns").first()).toBeVisible();
  });

  // 測試原因／保護點（TC-005）：驗證全系統依《醫療法》第 70 條絕不提供任何刪除病人按鈕，且後端不設 DELETE /api/v1/patients/{id} 端點。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-05、§T-13；測試案例.md TC-005
  test("TC-005：病人列表與詳情頁絕無刪除病人按鈕，且後端不提供硬刪除端點", async ({ page }) => {
    await loginAsClinicUser(page, "owner.dr@medhub.local");
    await page.goto("/patients");
    await expect(page.getByText("林志明")).toBeVisible();
    await expect(page.getByRole("button", { name: /刪除/ })).toHaveCount(0);

    // 進入病人詳情頁確認同樣無刪除按鈕並取得 ID 試打 DELETE
    await page.getByRole("link", { name: "林志明" }).click();
    await page.waitForURL("**/patients/*");
    await expect(page.getByTestId("patient-detail-chart-no")).toBeVisible();
    await expect(page.getByRole("button", { name: /刪除/ })).toHaveCount(0);

    const patientId = page.url().split("/patients/")[1] ?? "";
    const delRes = await apiJsonFromPage(page, `/api/v1/patients/${patientId}`, {
      method: "DELETE",
    });
    expect(delRes.status).toBe(405);
  });

  // 測試原因／保護點（TC-006）：確保診所管理員與櫃檯人員在介面無欄位規則／高權限政策編輯入口，且直打 API 均被後端回 403 FORBIDDEN。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-03、§T-04；測試案例.md TC-006
  test("TC-006：管理員與櫃檯人員無高權限設定編輯入口且直打 API 均回 403 FORBIDDEN", async ({
    page,
  }) => {
    // 1. 診所管理員僅可唯讀診所基本資料，無表單欄位規則與高權限政策分頁
    await loginAsClinicUser(page, "admin@medhub.local");
    await page.goto("/clinic/settings");
    await expect(page.getByRole("tab", { name: "表單欄位規則" })).toHaveCount(0);
    await expect(page.getByRole("tab", { name: "高權限政策開關" })).toHaveCount(0);

    const adminFieldRes = await apiJsonFromPage(page, "/api/v1/clinic/field-settings", {
      method: "PUT",
      body: { items: [] },
    });
    expect(adminFieldRes.status).toBe(403);
    const adminPolicyRes = await apiJsonFromPage(page, "/api/v1/clinic/policies", {
      method: "PATCH",
      body: { allowPasswordLogin: true, allowBadgeLogin: true },
    });
    expect(adminPolicyRes.status).toBe(403);

    // 2. 櫃檯人員無設定導覽入口，強制進入 /clinic/settings 被導離，且直打 API 回 403
    await loginAsClinicUser(page, "reception@medhub.local");
    await expect(page.getByRole("link", { name: "診所設定" })).toHaveCount(0);
    await page.goto("/clinic/settings");
    await page.waitForURL("**/dashboard");

    const recFieldRes = await apiJsonFromPage(page, "/api/v1/clinic/field-settings", {
      method: "PUT",
      body: { items: [] },
    });
    expect(recFieldRes.status).toBe(403);
    const recPolicyRes = await apiJsonFromPage(page, "/api/v1/clinic/policies", {
      method: "PATCH",
      body: { allowPasswordLogin: true, allowBadgeLogin: true },
    });
    expect(recPolicyRes.status).toBe(403);
  });

  // 測試原因／保護點（TC-007）：驗證將病人預置欄位先設必填再切隱藏時，前端立即連動關閉必填；後端直打矛盾組合回 400 阻擋。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-03、§T-12；測試案例.md TC-007
  test("TC-007：隱藏欄位前端自動取消必填，後端收到隱藏＋必填矛盾組合嚴格回 400", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "owner.dr@medhub.local");
    await page.goto("/clinic/settings");
    await page.getByRole("tab", { name: "表單欄位規則" }).click();

    const notesVis = page.getByTestId("field-patient-notes-visible");
    const notesReq = page.getByTestId("field-patient-notes-required");
    await notesReq.check();
    await expect(notesReq).toBeChecked();

    await notesVis.uncheck();
    await expect(notesReq).not.toBeChecked();
    await expect(notesReq).toBeDisabled();

    await page.getByRole("button", { name: "儲存" }).click();
    await expect(page.getByText("表單欄位規則已更新並記錄高敏感安全稽核。")).toBeVisible();

    // 後端直打矛盾組合 isVisible=false + isRequired=true
    const conflictRes = await apiJsonFromPage(page, "/api/v1/clinic/field-settings", {
      method: "PUT",
      body: {
        items: [
          {
            scope: "PATIENT",
            fieldKey: "notes",
            isVisible: false,
            isRequired: true,
            requiredRoles: [],
          },
        ],
      },
    });
    expect(conflictRes.status).toBe(400);
    expect(conflictRes.body?.code).toBe("FIELD_SETTING_RULE_VIOLATION");

    // 還原 notes 顯示狀態
    await notesVis.check();
    await page.getByRole("button", { name: "儲存" }).click();
    await expect(page.getByText("表單欄位規則已更新並記錄高敏感安全稽核。")).toBeVisible();
  });

  // 測試原因／保護點（TC-008）：驗證櫃檯建檔自動配發全診所唯一且唯讀不可改之 P 前綴病歷號，重整頁面資料完整留存。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-05、§T-13；測試案例.md TC-008
  test("TC-008：櫃檯初診建檔自動配發唯一唯讀 P 病歷號並於重整後保留", async ({ page }) => {
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto("/patients");
    await page.getByRole("button", { name: "新增初診病人" }).click();

    const dialog = page.getByRole("dialog");
    await dialog.locator("#create-patient-name").fill("張建國");
    await dialog.locator("#create-patient-gender").selectOption("MALE");
    await dialog.locator("#create-patient-birth-date").fill("1988-06-15");
    await dialog.locator("#create-patient-phone").fill("0933444555");
    await dialog.locator("#create-patient-address").fill("台北市信義區松仁路 99 號");
    await dialog.locator("#create-patient-id-type").selectOption("NATIONAL_ID");
    await dialog.locator("#create-patient-id-number").fill("B123456780");
    await dialog.getByRole("button", { name: "建立病人並配發病歷號" }).click();

    const banner = page.getByTestId("patient-created-banner");
    await expect(banner).toBeVisible();
    const bannerText = (await banner.textContent()) ?? "";
    const chartMatch = bannerText.match(/P\d{6,}/);
    expect(chartMatch).not.toBeNull();
    const issuedChartNo = chartMatch?.[0] ?? "";

    await page.reload();
    await expect(page.getByTestId(`patient-row-${issuedChartNo}`)).toContainText("張建國");
    await page.getByRole("link", { name: "張建國" }).click();
    await page.waitForURL("**/patients/*");
    await expect(page.locator("#detail-patient-chart-no")).toHaveValue(issuedChartNo);
    await expect(page.locator("#detail-patient-chart-no")).toBeDisabled();
  });

  // 測試原因／保護點（TC-009）：驗證外籍護照與居留證（含國際電話／海外住址）均可順利建檔並配發唯一病歷號（E3 非本國籍友善）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-05；測試案例.md TC-009
  test("TC-009：外籍護照與居留證病人可正常建檔配發病歷號（E3）", async ({ page }) => {
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto("/patients");

    // 1. 護照旅客
    await page.getByRole("button", { name: "新增初診病人" }).click();
    let dialog = page.getByRole("dialog");
    await dialog.locator("#create-patient-name").fill("Tanaka Kenji");
    await dialog.locator("#create-patient-gender").selectOption("MALE");
    await dialog.locator("#create-patient-birth-date").fill("1991-04-12");
    await dialog.locator("#create-patient-phone").fill("+81-90-8877-6655");
    await dialog.locator("#create-patient-address").fill("Hotel Okura Taipei Room 805");
    await dialog.locator("#create-patient-id-type").selectOption("PASSPORT");
    await dialog.locator("#create-patient-id-number").fill("JP99887766");
    await dialog.getByRole("button", { name: "建立病人並配發病歷號" }).click();
    await expect(page.getByTestId("patient-created-banner")).toContainText("Tanaka Kenji");

    // 2. 居留證（新式統一證號）
    await page.getByRole("button", { name: "新增初診病人" }).click();
    dialog = page.getByRole("dialog");
    await dialog.locator("#create-patient-name").fill("Nguyen Thi Minh");
    await dialog.locator("#create-patient-gender").selectOption("FEMALE");
    await dialog.locator("#create-patient-birth-date").fill("1995-09-02");
    await dialog.locator("#create-patient-phone").fill("0955111222");
    await dialog.locator("#create-patient-address").fill("新北市板橋區文化路一段 10 號");
    await dialog.locator("#create-patient-id-type").selectOption("RESIDENT_CERT");
    await dialog.locator("#create-patient-id-number").fill("A800000014");
    await dialog.getByRole("button", { name: "建立病人並配發病歷號" }).click();
    await expect(page.getByTestId("patient-created-banner")).toContainText("Nguyen Thi Minh");
  });

  // 測試原因／保護點（TC-010）：驗證未報戶口新生兒可選擇「暫無證件」且證件號留空完成建檔並配發唯一病歷號（E3）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-05；測試案例.md TC-010
  test("TC-010：未報戶口新生兒選「暫無證件」可順利建檔並配發病歷號（E3）", async ({ page }) => {
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto("/patients");
    await page.getByRole("button", { name: "新增初診病人" }).click();

    const dialog = page.getByRole("dialog");
    await dialog.locator("#create-patient-name").fill("林寶寶");
    await dialog.locator("#create-patient-gender").selectOption("FEMALE");
    await dialog.locator("#create-patient-birth-date").fill("2026-12-20");
    await dialog.locator("#create-patient-phone").fill("0911222333");
    await dialog.locator("#create-patient-address").fill("台北市大安區仁愛路四段 120 號");
    await dialog.locator("#create-patient-id-type").selectOption("NONE");
    await expect(dialog.locator("#create-patient-id-number")).toBeDisabled();
    await dialog.getByRole("button", { name: "建立病人並配發病歷號" }).click();

    await expect(page.getByTestId("patient-created-banner")).toContainText("林寶寶");
  });

  // 測試原因／保護點（TC-011）：驗證相同證件類型＋號碼 A123456789 觸發第二層硬阻擋（E1），提示原病歷號並可一鍵選取原病人。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-06；測試案例.md TC-011
  test("TC-011：重複證件觸發硬阻擋 E1 並提供一鍵選取既有原病人引導", async ({ page }) => {
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto("/patients");
    await page.getByRole("button", { name: "新增初診病人" }).click();

    const dialog = page.getByRole("dialog");
    await dialog.locator("#create-patient-name").fill("林志明重複試建");
    await dialog.locator("#create-patient-gender").selectOption("MALE");
    await dialog.locator("#create-patient-birth-date").fill("1985-03-15");
    await dialog.locator("#create-patient-phone").fill("0911222333");
    await dialog.locator("#create-patient-address").fill("台北市大安區仁愛路 1 號");
    await dialog.locator("#create-patient-id-type").selectOption("NATIONAL_ID");
    await dialog.locator("#create-patient-id-number").fill("A123456789");
    await dialog.getByRole("button", { name: "建立病人並配發病歷號" }).click();

    const e1Banner = dialog.getByTestId("duplicate-e1-banner");
    await expect(e1Banner).toBeVisible();
    await expect(e1Banner).toContainText("P000001");
    await expect(e1Banner).toContainText("林志明");

    await e1Banner.getByRole("button", { name: "一鍵選取原病人" }).click();
    await page.waitForURL("**/patients/*");
    await expect(page.getByTestId("patient-detail-chart-no")).toHaveText("P000001");
  });

  // 測試原因／保護點（TC-012）：驗證無證件病人同姓名＋生日觸發第三層軟警示 E2，先取消確認未建檔，二次確認後方新建不同病歷號。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-06；測試案例.md TC-012
  test("TC-012：無證件同姓名＋生日觸發 E2 軟警示，取消不建檔、二次確認配發全新病歷號", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto("/patients");
    await page.getByRole("button", { name: "新增初診病人" }).click();

    const dialog = page.getByRole("dialog");
    await dialog.locator("#create-patient-name").fill("王小明");
    await dialog.locator("#create-patient-gender").selectOption("MALE");
    await dialog.locator("#create-patient-birth-date").fill("1990-05-01");
    await dialog.locator("#create-patient-phone").fill("0977000111");
    await dialog.locator("#create-patient-address").fill("台北市松山區民生東路 1 號");
    await dialog.locator("#create-patient-id-type").selectOption("NONE");
    await dialog.getByRole("button", { name: "建立病人並配發病歷號" }).click();

    const e2Banner = dialog.getByTestId("duplicate-e2-banner");
    await expect(e2Banner).toBeVisible();
    await expect(e2Banner).toContainText("P000002");
    await expect(e2Banner).toContainText("相同姓名＋出生年月日");

    // 1. 點取消確認尚未建檔
    await e2Banner.getByRole("button", { name: "取消（不建檔）" }).click();
    await expect(e2Banner).toHaveCount(0);
    const beforeConfirm = await apiJsonFromPage(page, "/api/v1/patients?q=0977000111");
    expect((beforeConfirm.body?.total as number) ?? -1).toBe(0);

    // 2. 再次送出並點二次確認建立新病歷號
    await dialog.getByRole("button", { name: "建立病人並配發病歷號" }).click();
    await expect(e2Banner).toBeVisible();
    await e2Banner.getByRole("button", { name: "確為不同人，確認建立新病歷號" }).click();

    const createdBanner = page.getByTestId("patient-created-banner");
    await expect(createdBanner).toBeVisible();
    await expect(createdBanner).not.toContainText("P000002");
  });

  // 測試原因／保護點（TC-013）：驗證無證件病人同姓名＋電話（不同生日）同樣觸發 E2 軟警示，二次確認後方新建。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-06；測試案例.md TC-013
  test("TC-013：無證件同姓名＋電話觸發 E2 軟警示並支援二次確認新建", async ({ page }) => {
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto("/patients");
    await page.getByRole("button", { name: "新增初診病人" }).click();

    const dialog = page.getByRole("dialog");
    await dialog.locator("#create-patient-name").fill("陳小美");
    await dialog.locator("#create-patient-gender").selectOption("FEMALE");
    await dialog.locator("#create-patient-birth-date").fill("1999-02-02");
    await dialog.locator("#create-patient-phone").fill("0912345678");
    await dialog.locator("#create-patient-address").fill("台北市士林區中正路 5 號");
    await dialog.locator("#create-patient-id-type").selectOption("NONE");
    await dialog.getByRole("button", { name: "建立病人並配發病歷號" }).click();

    const e2Banner = dialog.getByTestId("duplicate-e2-banner");
    await expect(e2Banner).toBeVisible();
    await expect(e2Banner).toContainText("P000004");
    await expect(e2Banner).toContainText("相同姓名＋聯絡電話");

    await e2Banner.getByRole("button", { name: "確為不同人，確認建立新病歷號" }).click();
    const createdBanner = page.getByTestId("patient-created-banner");
    await expect(createdBanner).toBeVisible();
    await expect(createdBanner).not.toContainText("P000004");
  });

  // 測試原因／保護點（TC-014）：驗證五條件模糊快查（姓名、聯絡電話、證件號碼、出生年月日、病歷號）皆即時精準命中對應病人與病歷號。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-07；測試案例.md TC-014
  test("TC-014：五條件即時模糊快查（姓名／電話／證件／生日／病歷號）皆精準命中", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto("/patients");
    const searchInput = page.getByLabel("病人快速查詢");

    // 1. 姓名
    await searchInput.fill("林志明");
    await expect(page.getByTestId("patient-row-P000001")).toBeVisible();

    // 2. 聯絡電話
    await searchInput.fill("0912345678");
    await expect(page.getByTestId("patient-row-P000004")).toBeVisible();

    // 3. 證件號碼
    await searchInput.fill("US987654321");
    await expect(page.getByTestId("patient-row-P000003")).toBeVisible();

    // 4. 出生年月日
    await searchInput.fill("1990-05-01");
    await expect(page.getByTestId("patient-row-P000002")).toBeVisible();

    // 5. 病歷號
    await searchInput.fill("P000003");
    await expect(page.getByTestId("patient-row-P000003")).toContainText(
      "Alexander Montgomery-Smith",
    );
  });

  // 測試原因／保護點（TC-015）：驗證後台將「病人備註」設為隱藏、「緊急聯絡人」設為必填後，櫃檯建檔頁即時隱藏病人備註並攔截未填緊急聯絡人，補填即過。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-05、§T-13；測試案例.md TC-015
  test("TC-015：動態欄位規則即時驅動櫃檯建檔（隱藏病人備註＋必填緊急聯絡人）", async ({
    page,
  }) => {
    // 1. 負責人設定規則
    await loginAsClinicUser(page, "owner.dr@medhub.local");
    await page.goto("/clinic/settings");
    await page.getByRole("tab", { name: "表單欄位規則" }).click();
    await page.getByTestId("field-patient-notes-visible").uncheck();
    await page.getByTestId("field-patient-emergency_contact-required").check();
    await page.getByRole("button", { name: "儲存" }).click();
    await expect(page.getByText("表單欄位規則已更新並記錄高敏感安全稽核。")).toBeVisible();

    // 2. 櫃檯登入測試動態建檔
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto("/patients");
    await page.getByRole("button", { name: "新增初診病人" }).click();
    const dialog = page.getByRole("dialog");

    await expect(dialog.locator("#create-patient-notes")).toHaveCount(0);
    await dialog.locator("#create-patient-name").fill("動態欄位驗證病人");
    await dialog.locator("#create-patient-gender").selectOption("FEMALE");
    await dialog.locator("#create-patient-birth-date").fill("1993-07-07");
    await dialog.locator("#create-patient-phone").fill("0966123456");
    await dialog.locator("#create-patient-address").fill("台北市內湖區瑞光路 1 號");
    await dialog.locator("#create-patient-id-type").selectOption("NONE");
    await dialog.getByRole("button", { name: "建立病人並配發病歷號" }).click();
    await expect(dialog.getByRole("alert")).toContainText("緊急聯絡人");

    await dialog.locator("#create-patient-ec-name").fill("家屬張小姐");
    await dialog.locator("#create-patient-ec-relation").fill("配偶");
    await dialog.locator("#create-patient-ec-phone").fill("0966999888");
    await dialog.getByRole("button", { name: "建立病人並配發病歷號" }).click();
    await expect(page.getByTestId("patient-created-banner")).toContainText("動態欄位驗證病人");

    // 3. 還原規則
    await loginAsClinicUser(page, "owner.dr@medhub.local");
    await page.goto("/clinic/settings");
    await page.getByRole("tab", { name: "表單欄位規則" }).click();
    await page.getByTestId("field-patient-notes-visible").check();
    await page.getByTestId("field-patient-emergency_contact-required").uncheck();
    await page.getByRole("button", { name: "儲存" }).click();
    await expect(page.getByText("表單欄位規則已更新並記錄高敏感安全稽核。")).toBeVisible();
  });

  // 測試原因／保護點（TC-016）：驗證櫃檯可編輯既有病人聯絡電話與住址並重整留存，且原病歷號唯讀不可編輯並全程不變。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-05、§T-13；測試案例.md TC-016
  test("TC-016：編輯既有病人電話與住址重整留存，且原病歷號唯讀完全不變", async ({ page }) => {
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto("/patients");
    await page.getByRole("link", { name: "林志明" }).click();
    await page.waitForURL("**/patients/*");

    const chartInput = page.locator("#detail-patient-chart-no");
    await expect(chartInput).toHaveValue("P000001");
    await expect(chartInput).toBeDisabled();

    await page.locator("#detail-patient-phone").fill("0911-999-888");
    await page.locator("#detail-patient-address").fill("台北市大安區復興南路一段 200 號");
    await page.getByRole("button", { name: "儲存行政資料" }).click();
    await expect(page.getByText("病人行政基本資料已更新並記錄稽核軌跡。")).toBeVisible();

    await page.reload();
    await expect(page.locator("#detail-patient-chart-no")).toHaveValue("P000001");
    await expect(page.locator("#detail-patient-phone")).toHaveValue("0911-999-888");
    await expect(page.locator("#detail-patient-address")).toHaveValue(
      "台北市大安區復興南路一段 200 號",
    );
  });

  // 測試原因／保護點（TC-024）：驗證護理師、藥師、醫師三角色均可直接維護三態過敏史與重大註記並留存最後異動人，而純櫃檯無展開與編輯權且 API 回 403。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-09、§T-13；測試案例.md TC-024
  test("TC-024：護理師／藥師／醫師直接維護過敏史三態與重大註記，純櫃檯無編輯權且回 403", async ({
    page,
  }) => {
    // 1. 護理師設為 NKDA
    await loginAsClinicUser(page, "nurse@medhub.local");
    await page.goto("/patients");
    await page.getByTestId("patient-row-P000001").getByRole("link", { name: "林志明" }).click();
    await page.waitForURL("**/patients/*");
    const patientId = page.url().split("/patients/")[1] ?? "";

    await page.getByTestId(`allergy-badge-${patientId}`).click();
    let drawer = page.getByTestId("allergy-drawer");
    await drawer.locator('input[name="allergyStatus"][value="NKDA"]').check();
    await drawer.getByRole("button", { name: "儲存過敏史與重大註記" }).click();
    await expect(drawer.getByText("過敏史與重大臨床註記已更新並寫入臨床專屬留痕。")).toBeVisible();
    await expect(drawer).toContainText("李怡君");

    // 2. 藥師改為 HAS_ALLERGY 並新增過敏藥 Amoxicillin
    await loginAsClinicUser(page, "pharmacist@medhub.local");
    await page.goto(`/patients/${patientId}`);
    await page.getByTestId(`allergy-badge-${patientId}`).click();
    drawer = page.getByTestId("allergy-drawer");
    await drawer.getByRole("button", { name: "新增過敏原" }).click();
    const itemCard = drawer.getByTestId("allergy-active-item-0");
    await itemCard.getByLabel(/過敏原名稱/).fill("Amoxicillin");
    await itemCard.getByLabel(/嚴重程度/).selectOption("SEVERE");
    await itemCard.getByLabel(/過敏反應症狀/).fill("全身皮疹與呼吸急促");
    await drawer.getByRole("button", { name: "儲存過敏史與重大註記" }).click();
    await expect(drawer.getByText("過敏史與重大臨床註記已更新並寫入臨床專屬留痕。")).toBeVisible();
    await expect(drawer).toContainText("黃志豪");

    // 3. 醫師補重大臨床註記並重整確認保留
    await loginAsClinicUser(page, "doctor@medhub.local");
    await page.goto(`/patients/${patientId}`);
    // 防窺檢查：未點 ⚠️ 前頁面不得出現 Amoxicillin
    await expect(page.locator("body")).not.toContainText("Amoxicillin");
    await page.getByTestId(`allergy-badge-${patientId}`).click();
    drawer = page.getByTestId("allergy-drawer");
    await drawer.locator("#allergy-major-clinical-notes").fill("蠶豆症，禁用磺胺類藥物");
    await drawer.getByRole("button", { name: "儲存過敏史與重大註記" }).click();
    await expect(drawer.getByText("過敏史與重大臨床註記已更新並寫入臨床專屬留痕。")).toBeVisible();

    await page.reload();
    await expect(page.locator("body")).not.toContainText("蠶豆症");
    await page.getByTestId(`allergy-badge-${patientId}`).click();
    drawer = page.getByTestId("allergy-drawer");
    await expect(drawer.locator("#allergy-major-clinical-notes")).toHaveValue(
      "蠶豆症，禁用磺胺類藥物",
    );
    await expect(drawer).toContainText("陳建宏");

    // 4. 純櫃檯僅見防窺警示鈕且不得展開或編輯，直打 PUT /allergies 回 403
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto(`/patients/${patientId}`);
    await expect(page.locator("body")).not.toContainText("Amoxicillin");
    await expect(page.locator("body")).not.toContainText("蠶豆症");
    await page.getByTestId(`allergy-badge-${patientId}`).click();
    await expect(page.getByTestId("allergy-drawer")).toHaveCount(0);
    await expect(page.getByText(/沒有展開檢視過敏史明細之權限/)).toBeVisible();

    const recPutRes = await apiJsonFromPage(page, `/api/v1/patients/${patientId}/allergies`, {
      method: "PUT",
      body: { allergyStatus: "NKDA", items: [], removals: [] },
    });
    expect(recPutRes.status).toBe(403);
  });

  // 測試原因／保護點（TC-025）：驗證醫師解除既有 2 筆過敏項之一後，有效清單僅剩 1 筆，且重整後底層留存 REMOVED 解除紀錄、操作者與原因及留痕時間軸。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §T-09、§T-13；測試案例.md TC-025
  test("TC-025：醫師軟解除誤植過敏項目後僅剩 1 筆有效，且完整留存 REMOVED 與異動軌跡", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "doctor@medhub.local");
    await page.goto("/patients");
    const row = page.getByTestId("patient-row-P000004");
    await expect(row).toBeVisible();
    // 列表防窺檢查（TC-023 前置驗證）：未點 ⚠️ 前絕不曝光 Penicillin / NSAIDs / 懷孕
    await expect(page.locator("body")).not.toContainText("Penicillin");
    await expect(page.locator("body")).not.toContainText("NSAIDs");
    await expect(page.locator("body")).not.toContainText("懷孕");

    await row.getByRole("link", { name: "陳小美" }).click();
    await page.waitForURL("**/patients/*");
    const patientId = page.url().split("/patients/")[1] ?? "";

    await page.getByTestId(`allergy-badge-${patientId}`).click();
    let drawer = page.getByTestId("allergy-drawer");
    await expect(drawer.getByTestId("allergy-active-item-0")).toBeVisible();
    await expect(drawer.getByTestId("allergy-active-item-1")).toBeVisible();

    // 軟解除第 2 筆（NSAIDs）並填寫解除原因
    await drawer.getByTestId("allergy-remove-btn-1").click();
    await drawer.getByPlaceholder(/確認誤植/).fill("經專科藥物測試確認排除過敏");
    await drawer.getByRole("button", { name: "儲存過敏史與重大註記" }).click();
    await expect(drawer.getByText("過敏史與重大臨床註記已更新並寫入臨床專屬留痕。")).toBeVisible();

    // 重整後再次點開 ⚠️ 驗證僅剩 1 筆有效，且軟解除歷史與留痕完整留存
    await page.reload();
    await expect(page.locator("body")).not.toContainText("Penicillin");
    await page.getByTestId(`allergy-badge-${patientId}`).click();
    drawer = page.getByTestId("allergy-drawer");
    await expect(drawer.getByTestId("allergy-active-item-0")).toBeVisible();
    await expect(drawer.getByTestId("allergy-active-item-1")).toHaveCount(0);

    const removedSection = drawer.getByTestId("allergy-removed-history");
    await expect(removedSection).toBeVisible();
    await expect(removedSection).toContainText("REMOVED");
    await expect(removedSection).toContainText("經專科藥物測試確認排除過敏");
    await expect(removedSection).toContainText("陳建宏");
    await expect(drawer.getByTestId("allergy-logs-section")).toContainText("陳建宏");
  });

  // 測試原因／保護點（02_01 前置能力綜合驗收）：驗證護理師填寫初診健康背景＋多家他院用藥軟停用、負責人 GRANT ALLERGY_READ 0 秒生效唯讀、及平台管理員零臨床權限 403。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §測試與驗收條件 #2
  test("02_01 前置驗收：初診健康背景多家他院用藥、ALLERGY_READ 0 秒授權與平台管理員 403", async ({
    page,
    browser,
  }) => {
    // 1. 護理師填寫初診健康背景與 2 家他院用藥
    await loginAsClinicUser(page, "nurse@medhub.local");
    await page.goto("/patients");
    await page.getByTestId("patient-row-P000001").getByRole("link", { name: "林志明" }).click();
    await page.waitForURL("**/patients/*");
    const patientId = page.url().split("/patients/")[1] ?? "";

    const panel = page.getByTestId("clinical-background-panel");
    await panel.locator("#clinical-past-medical").fill("高血壓 5 年、輕度高血脂");
    await panel.locator("#clinical-surgical").fill("2019 年闌尾切除術");
    await panel.locator("#clinical-family-social").fill("父親高血壓；不抽菸偶爾小酌");
    await panel.locator("#clinical-special-notes").fill("近期無旅遊與接觸史（TOCC 正常）");

    await panel.getByRole("button", { name: "新增一筆他院用藥" }).click();
    const med0 = panel.getByTestId("external-med-active-0");
    await med0.getByLabel(/他院名稱/).fill("台大醫院");
    await med0.getByLabel(/藥名或外觀描述/).fill("Amlodipine 5mg");
    await med0.getByLabel(/劑量與用法備註/).fill("每日早上 1 顆");

    await panel.getByRole("button", { name: "新增一筆他院用藥" }).click();
    const med1 = panel.getByTestId("external-med-active-1");
    await med1.getByLabel(/他院名稱/).fill("長庚紀念醫院");
    await med1.getByLabel(/藥名或外觀描述/).fill("Atorvastatin 20mg");
    await med1.getByLabel(/劑量與用法備註/).fill("每晚睡前 1 顆");

    await panel.getByRole("button", { name: "儲存初診健康背景" }).click();
    await expect(panel.getByText("初診健康背景與他院用藥已更新並保留異動紀錄。")).toBeVisible();

    await page.reload();
    await expect(page.locator("#clinical-past-medical")).toHaveValue("高血壓 5 年、輕度高血脂");
    await expect(page.getByTestId("external-med-active-0")).toBeVisible();
    await expect(page.getByTestId("external-med-active-1")).toBeVisible();

    // 2. 雙工作階段驗證 ALLERGY_READ 0 秒 GRANT（負責人於 /staff 授予櫃檯 ALLERGY_READ，櫃檯不重登立即唯讀展開）
    const receptionContext = await browser.newContext();
    const receptionPage = await receptionContext.newPage();
    await loginAsClinicUser(receptionPage, "reception@medhub.local");
    await receptionPage.goto(`/patients/${patientId}`);

    // 授權前：純櫃檯無法寫入初診健康背景（403）
    const recBgRes = await apiJsonFromPage(
      receptionPage,
      `/api/v1/patients/${patientId}/clinical-background`,
      { method: "PUT", body: { pastMedicalHistory: "越權測試", externalMedications: [] } },
    );
    expect(recBgRes.status).toBe(403);

    // 負責人開 /staff 授予 吳佳穎（reception@medhub.local）GRANT: ALLERGY_READ
    await loginAsClinicUser(page, "owner.dr@medhub.local");
    await page.goto("/staff");
    const recRow = page.locator("tr", { hasText: "reception@medhub.local" });
    await recRow.getByRole("button", { name: "編輯" }).click();
    const staffDialog = page.getByRole("dialog");
    await staffDialog.getByLabel("展開檢視防窺過敏史與重大臨床註記（唯讀）").check();
    await staffDialog.getByRole("button", { name: "儲存變更" }).click();
    await expect(staffDialog).toHaveCount(0);

    // 櫃檯免重登直接重整即刻展開防窺 ⚠️（唯讀模式）且寫入仍 403
    await receptionPage.reload();
    await receptionPage.getByTestId(`allergy-badge-${patientId}`).click();
    const recDrawer = receptionPage.getByTestId("allergy-drawer");
    await expect(recDrawer).toBeVisible();
    await expect(recDrawer).toContainText("唯讀");
    await expect(recDrawer.locator("#allergy-major-clinical-notes")).toHaveValue(
      "蠶豆症，禁用磺胺類藥物",
    );
    await expect(recDrawer.getByRole("button", { name: "儲存過敏史與重大註記" })).toHaveCount(0);
    await receptionContext.close();

    // 負責人還原櫃檯個人權限覆寫
    await recRow.getByRole("button", { name: "編輯" }).click();
    const resetDialog = page.getByRole("dialog");
    await resetDialog.getByRole("button", { name: "恢復為純角色預設" }).click();
    await resetDialog.getByRole("button", { name: "儲存變更" }).click();
    await expect(resetDialog).toHaveCount(0);

    // 3. 平台管理員呼叫病人與設定 API 一律 403（零臨床資料隔離）
    await loginAsPlatformAdmin(page);
    const platRes = await apiJsonFromPage(page, "/api/v1/patients");
    expect(platRes.status).toBe(403);
  });
});
