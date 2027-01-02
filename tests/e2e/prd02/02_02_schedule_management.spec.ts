import { expect, type Page, test } from "@playwright/test";

const DEMO_PASSWORD = process.env.E2E_DEMO_PASSWORD ?? "MedHubDev123!";
const PLATFORM_EMAIL = process.env.E2E_PLATFORM_EMAIL ?? "platform@medhub.local";
const PLATFORM_PASSWORD = process.env.E2E_PLATFORM_PASSWORD ?? "MedHubPlatform123!";

function getTaipeiDateIso(offsetDays = 0): string {
  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Taipei",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  const baseStr = formatter.format(new Date());
  if (offsetDays === 0) {
    return baseStr;
  }
  const [y, m, d] = baseStr.split("-").map(Number);
  const dt = new Date(Date.UTC(y ?? 2027, (m ?? 1) - 1, d ?? 1));
  dt.setUTCDate(dt.getUTCDate() + offsetDays);
  const yy = dt.getUTCFullYear();
  const mm = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(dt.getUTCDate()).padStart(2, "0");
  return `${yy}-${mm}-${dd}`;
}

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

test.describe.serial("PRD 02_02：診間維護、動態班別時段、週表範本與診次排班（7 條 TC 真實畫面全量自測）", () => {
  // 測試原因／保護點（TC-026、02_02/D-03）：驗證管理員進入排班管理具備預設早／午／晚三段班別，可修改班別時間、新增自訂班別、
  // 偵測半開區間交錯時自動跳出交錯派單優先序（預設後班 2）與右側黃色說明框、一鍵互換優先序並軟停用自訂班別，重整持久化留存。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §開發與自測追蹤清單 T-04、T-10；測試案例.md TC-026
  test("TC-026：預設三段班別齊備，支援動態自訂班別、交錯優先序黃色說明框、停用與重整持久化", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "admin@medhub.local");
    await page.getByRole("link", { name: "排班管理" }).click();
    await page.waitForURL("**/schedule");

    await page.getByRole("tab", { name: "動態班別時段" }).click();
    await expect(page.getByTestId("shift-row-早診")).toContainText("08:30–12:00");
    await expect(page.getByTestId("shift-row-午診")).toContainText("14:00–17:30");
    await expect(page.getByTestId("shift-row-晚診")).toContainText("18:30–21:30");

    // 1. 新增緊鄰不交錯班別「特約午間 12:30–14:00」：絕不顯示交錯黃框
    await page.locator("#shift-create-name").fill("特約午間");
    await page.locator("#shift-create-start").fill("12:30");
    await page.locator("#shift-create-end").fill("14:00");
    await expect(page.getByTestId("shift-overlap-priority-callout")).toHaveCount(0);
    await page.getByTestId("shift-create-submit").click();
    await expect(page.getByTestId("shift-row-特約午間")).toContainText("12:30–14:00");

    // 2. 新增與早診（08:30–12:00）真正交錯之「早午交接班 11:45–13:00」：自動出現交錯優先序（預設 2）＋右側黃色提示框
    await page.locator("#shift-create-name").fill("早午交接班");
    await page.locator("#shift-create-start").fill("11:45");
    await page.locator("#shift-create-end").fill("13:00");
    await expect(page.getByTestId("shift-overlap-priority-callout")).toBeVisible();
    await expect(page.locator("#shift-create-priority")).toHaveValue("2");
    await page.getByTestId("shift-create-submit").click();

    await expect(page.getByTestId("shift-overlap-groups-card")).toBeVisible();
    await expect(page.getByTestId("shift-row-早午交接班")).toContainText("交錯派單優先序：2");

    // 一鍵原子互換優先序（早診 3 / 早午交接班 2 / 特約午間 1）
    await page.getByTestId("quick-priority-早診").fill("3");
    await page.getByTestId("quick-priority-早午交接班").fill("2");
    await page.getByTestId("quick-priority-特約午間").fill("1");
    await page.getByTestId("save-overlap-priorities-btn").click();
    await expect(page.getByTestId("shifts-notice")).toContainText("已原子更新交錯班別派單優先序");

    // 3. 停用「早午交接班」與「特約午間」，重整確認預設隱藏且勾選「顯示已停用項目」可查得留存
    await page.getByTestId("shift-toggle-btn-早午交接班").click();
    await expect(page.getByTestId("shift-row-早午交接班")).toHaveCount(0);
    await page.getByTestId("shift-toggle-btn-特約午間").click();
    await expect(page.getByTestId("shift-row-特約午間")).toHaveCount(0);

    // 4. 修改早診時間為 08:45–12:00 並重整驗證持久化，再復原為 08:30–12:00 供 TC-027 驗證
    await page.getByTestId("shift-edit-btn-早診").click();
    await page.getByTestId("shift-edit-start").fill("08:45");
    await page.getByTestId("shift-edit-save").click();
    await expect(page.getByTestId("shift-row-早診")).toContainText("08:45–12:00");

    await page.reload();
    await page.getByRole("tab", { name: "動態班別時段" }).click();
    await expect(page.getByTestId("shift-row-早診")).toContainText("08:45–12:00");
    await page.locator("#shifts-show-inactive").check();
    await expect(page.getByTestId("shift-row-特約午間")).toContainText("已停用");

    // 還原早診為 08:30–12:00
    await page.getByTestId("shift-edit-btn-早診").click();
    await page.getByTestId("shift-edit-start").fill("08:30");
    await page.getByTestId("shift-edit-save").click();
    await expect(page.getByTestId("shift-row-早診")).toContainText("08:30–12:00");
  });

  // 測試原因／保護點（TC-027／E11）：驗證修改「早診」班別模板時間為 09:00–12:30 後，昨日既有歷史診次仍忠實保持 08:30–12:00 不被破壞，
  // 僅明日新開早診套用新時間 09:00–12:30。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §開發與自測追蹤清單 T-04、T-06；測試案例.md TC-027
  test("TC-027：修改早診模板為 09:00–12:30 不破壞昨日歷史診次（08:30–12:00），明日新診次套用新時間", async ({
    page,
  }) => {
    const yesterday = getTaipeiDateIso(-1);
    const tomorrow = getTaipeiDateIso(1);

    await loginAsClinicUser(page, "admin@medhub.local");
    await page.goto("/schedule");

    // 1. 確認昨日已有早診 08:30–12:00 歷史診次
    const yestRowBefore = page.getByTestId(`session-row-${yesterday}-1 診`);
    await expect(yestRowBefore).toContainText("08:30–12:00");

    // 2. 將早診班別模板修改為 09:00–12:30
    await page.getByRole("tab", { name: "動態班別時段" }).click();
    await page.getByTestId("shift-edit-btn-早診").click();
    await page.getByTestId("shift-edit-start").fill("09:00");
    await page.getByTestId("shift-edit-end").fill("12:30");
    await page.getByTestId("shift-edit-save").click();
    await expect(page.getByTestId("shift-row-早診")).toContainText("09:00–12:30");

    // 3. 回門診診次表開設一筆明日早診（1 診＋王明德）
    await page.getByRole("tab", { name: "門診診次表" }).click();
    await page.locator("#session-create-date").fill(tomorrow);
    await page.locator("#session-create-room").selectOption({ label: "1 診" });
    await page.locator("#session-create-practitioner").selectOption({ index: 1 });
    await page
      .locator("#session-create-shift-source")
      .selectOption({ label: "早診（09:00–12:30）" });
    await page.getByTestId("session-create-submit").click();
    await expect(page.getByTestId("sessions-notice")).toBeVisible();

    // 4. 同時檢視昨日歷史診次（仍為 08:30–12:00）與明日新開早診（09:00–12:30）
    await expect(page.getByTestId(`session-row-${yesterday}-1 診`)).toContainText("08:30–12:00");
    await expect(page.getByTestId(`session-row-${tomorrow}-1 診`)).toContainText("09:00–12:30");
  });

  // 測試原因／保護點（TC-028、02_02/D-05）：驗證多診間維護與同時段多診間獨立開診（1 診＋王明德、2 診＋陳建宏含名額上限），
  // 並驗證同主診人員同時段跨開 3 診時前端顯示柔和非阻擋提示且仍可成功建立，重整完整保留。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §開發與自測追蹤清單 T-03、T-06、T-10；測試案例.md TC-028
  test("TC-028：多診間同時段獨立開診並列顯示，並支援同主診人員跨診間溫和提示不阻擋", async ({
    page,
  }) => {
    const today = getTaipeiDateIso(0);

    await loginAsClinicUser(page, "admin@medhub.local");
    await page.goto("/schedule");

    // 1. 診間維護確認 1 診、2 診並新增 3 診（檢查無硬刪除按鈕）
    await page.getByRole("tab", { name: "診間維護" }).click();
    await expect(page.getByTestId("room-row-1 診")).toBeVisible();
    await expect(page.getByTestId("room-row-2 診")).toBeVisible();
    await page.locator("#room-create-name").fill("3 診");
    await page.locator("#room-create-code").fill("R03");
    await page.locator("#room-create-desc").fill("私密檢查治療室");
    await page.getByTestId("room-create-submit").click();
    await expect(page.getByTestId("room-row-3 診")).toBeVisible();
    await expect(page.getByRole("button", { name: /刪除/ })).toHaveCount(0);

    // 2. 開設今日早診：1 診＋王明德（限額 20）與 2 診＋陳建宏（限額 25）
    await page.getByRole("tab", { name: "門診診次表" }).click();
    await page.locator("#session-create-date").fill(today);
    await page.locator("#session-create-room").selectOption({ label: "1 診" });
    await page.locator("#session-create-practitioner").selectOption({ label: "王明德（醫師）" });
    await page
      .locator("#session-create-shift-source")
      .selectOption({ label: "早診（09:00–12:30）" });
    await page.locator("#session-create-quota").fill("20");
    await page.getByTestId("session-create-submit").click();
    await expect(page.getByTestId(`session-row-${today}-1 診`)).toContainText("王明德");

    await page.locator("#session-create-date").fill(today);
    await page.locator("#session-create-room").selectOption({ label: "2 診" });
    await page.locator("#session-create-practitioner").selectOption({ label: "陳建宏（醫師）" });
    await page
      .locator("#session-create-shift-source")
      .selectOption({ label: "早診（09:00–12:30）" });
    await page.locator("#session-create-quota").fill("25");
    await page.getByTestId("session-create-submit").click();
    await expect(page.getByTestId(`session-row-${today}-2 診`)).toContainText("陳建宏");

    // 3. 測試 D-05：王明德同時段再開 3 診 -> 跳出柔和跨診間提示框但不阻擋送出！
    await page.locator("#session-create-room").selectOption({ label: "3 診" });
    await page.locator("#session-create-practitioner").selectOption({ label: "王明德（醫師）" });
    await expect(page.getByTestId("session-multi-room-warning")).toBeVisible();
    await page.getByTestId("session-create-submit").click();
    await expect(page.getByTestId(`session-row-${today}-3 診`)).toContainText("王明德");

    // 4. 重整門診表驗證三筆同時段診次並列持久化留存
    await page.reload();
    await expect(page.getByTestId(`session-row-${today}-1 診`)).toContainText("20");
    await expect(page.getByTestId(`session-row-${today}-2 診`)).toContainText("25");
    await expect(page.getByTestId(`session-row-${today}-3 診`)).toContainText("王明德");
  });

  // 測試原因／保護點（TC-029、02_02/D-06）：驗證建立每週固定門診表範本並一鍵套用下週診次，重複執行相同區間套用時完全安全冪等跳過重疊不生垃圾資料。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §開發與自測追蹤清單 T-05、T-10；測試案例.md TC-029
  test("TC-029：每週固定門診表範本一鍵套用產生下週診次，重複套用安全冪等跳過重疊", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "admin@medhub.local");
    await page.goto("/schedule");
    await page.getByRole("tab", { name: "每週固定範本" }).click();

    // 建立週一早診 1 診 王明德（名額 30）
    await page.locator("#weekly-day").selectOption("1");
    await page.locator("#weekly-shift").selectOption({ label: "早診（09:00–12:30）" });
    await page.locator("#weekly-room").selectOption({ label: "1 診" });
    await page.locator("#weekly-practitioner").selectOption({ label: "王明德（醫師）" });
    await page.locator("#weekly-quota").fill("30");
    await page.getByTestId("weekly-create-submit").click();
    await expect(page.getByTestId("weekly-templates-list")).toContainText("週一");

    // 建立週二午診 2 診 陳建宏（名額 25）
    await page.locator("#weekly-day").selectOption("2");
    await page.locator("#weekly-shift").selectOption({ label: "午診（14:00–17:30）" });
    await page.locator("#weekly-room").selectOption({ label: "2 診" });
    await page.locator("#weekly-practitioner").selectOption({ label: "陳建宏（醫師）" });
    await page.locator("#weekly-quota").fill("25");
    await page.getByTestId("weekly-create-submit").click();
    await expect(page.getByTestId("weekly-templates-list")).toContainText("週二");

    // 第一次一鍵套用下週（預設區間：下週一～下週日）→ 新建 2 筆、跳過 0 筆
    await page.getByTestId("weekly-apply-submit").click();
    await expect(page.getByTestId("weekly-apply-summary")).toContainText(
      "本次新建 2 筆診次｜重疊冪等跳過 0 筆",
    );

    // 第二次相同區間重複套用 → 新建 0 筆、重疊冪等跳過 2 筆
    await page.getByTestId("weekly-apply-submit").click();
    await expect(page.getByTestId("weekly-apply-summary")).toContainText(
      "本次新建 0 筆診次｜重疊冪等跳過 2 筆",
    );
  });

  // 測試原因／保護點（TC-032、02_02/D-05、D-07、D-09）：驗證班別時間倒掛 12:00–08:30 被前後端攔截、同日同診間重複開重疊診次被攔截 409、
  // 緊鄰 12:30–14:00 可順利建立，且整診代診＋停診後原時段可補開新診並留存安全稽核。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §開發與自測追蹤清單 T-04、T-06；測試案例.md TC-032
  test("TC-032：班別時間倒掛與同診間重疊開診皆硬阻擋，緊鄰與停診後補開正常放行", async ({
    page,
  }) => {
    const today = getTaipeiDateIso(0);

    await loginAsClinicUser(page, "admin@medhub.local");
    await page.goto("/schedule");

    // 1. 班別填 12:00–08:30 前端即時攔截，直打後端 API 亦回 400 SCHEDULE_INVALID_TIME_RANGE
    await page.getByRole("tab", { name: "動態班別時段" }).click();
    await page.locator("#shift-create-name").fill("倒掛測試班");
    await page.locator("#shift-create-start").fill("12:00");
    await page.locator("#shift-create-end").fill("08:30");
    await page.getByTestId("shift-create-submit").click();
    await expect(page.getByTestId("shifts-error")).toContainText("結束時間必須晚於開始時間");

    const badShiftRes = await apiJsonFromPage(page, "/api/v1/schedule/shift-templates", {
      method: "POST",
      body: { name: "倒掛API班", startTime: "12:00", endTime: "08:30" },
    });
    expect(badShiftRes.status).toBe(400);
    expect(badShiftRes.body?.code).toBe("SCHEDULE_INVALID_TIME_RANGE");

    // 2. 同日同診間（今日 1 診早診 09:00–12:30 已有診次）重複開重疊診次 -> 409 SCHEDULE_ROOM_TIME_CONFLICT
    await page.getByRole("tab", { name: "門診診次表" }).click();
    await page.locator("#session-create-date").fill(today);
    await page.locator("#session-create-room").selectOption({ label: "1 診" });
    await page.locator("#session-create-practitioner").selectOption({ label: "陳建宏（醫師）" });
    await page
      .locator("#session-create-shift-source")
      .selectOption({ label: "早診（09:00–12:30）" });
    await page.getByTestId("session-create-submit").click();
    await expect(page.getByTestId("sessions-error")).toContainText("不可重疊開診");

    // 3. 緊鄰 12:30–14:00 臨時自訂時段於 1 診可順利建立，接著實測整診代診＋停診＋原時段補開
    await page.locator("#session-create-shift-source").selectOption("__CUSTOM__");
    await page.locator("#session-create-custom-name").fill("午間特診");
    await page.locator("#session-create-custom-start").fill("12:30");
    await page.locator("#session-create-custom-end").fill("14:00");
    await page.getByTestId("session-create-submit").click();
    await expect(page.getByTestId("sessions-notice")).toContainText("已開設門診診次");

    // 對剛建之午間特診執行整診代診（陳建宏 -> 王明德）再停診
    const specialRow = page.locator("tr", { hasText: "午間特診" }).first();
    await expect(specialRow).toBeVisible();
    await specialRow.getByRole("button", { name: "整診代診" }).click();
    await page.locator("#session-sub-practitioner").selectOption({ label: "王明德（醫師）" });
    await page.locator("#session-sub-reason").fill("臨時交接代診");
    await page.getByTestId("session-sub-confirm").click();
    await expect(specialRow).toContainText("王明德");

    await specialRow.getByRole("button", { name: "停診" }).click();
    await page.locator("#session-suspend-reason").fill("設備檢修停診");
    await page.getByTestId("session-suspend-confirm").click();
    await expect(specialRow).toContainText("已停診");

    // 停診後釋放 PG Partial EXCLUDE 鎖：相同 1 診 12:30–14:00 可順利再開補診
    await page.locator("#session-create-custom-name").fill("午間補診");
    await page.getByTestId("session-create-submit").click();
    await expect(page.locator("tr", { hasText: "午間補診" }).first()).toBeVisible();
  });

  // 測試原因／保護點（TC-033、TC-062、02_02/D-08）：驗證櫃檯人員、護理師、醫師、藥師與平台管理員皆無側邊／頂部排班入口、
  // 直連 /schedule 被守門導離，且直打診間／班別／週表／開診／代診／停診寫入 API 一律回 403 FORBIDDEN。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §開發與自測追蹤清單 T-10；測試案例.md TC-033
  test("TC-033：櫃檯／護理師／醫師／藥師／平台管理員無排班入口且直打寫入 API 一律回 403", async ({
    page,
  }) => {
    const today = getTaipeiDateIso(0);
    // 先由管理員取得一筆有效診次與診間 ID 供後續測越權代診／停診
    await loginAsClinicUser(page, "admin@medhub.local");
    const sessionsRes = await apiJsonFromPage(
      page,
      `/api/v1/schedule/sessions?startDate=${today}&endDate=${today}`,
    );
    const firstSession = (sessionsRes.body?.items as Array<Record<string, string>>)[0];
    const targetSessionId = firstSession.id;
    const targetRoomId = firstSession.roomId;
    const targetPractitionerId = firstSession.practitionerId;

    const nonScheduleEmails = [
      "reception@medhub.local",
      "nurse@medhub.local",
      "doctor@medhub.local",
      "pharmacist@medhub.local",
    ];

    for (const email of nonScheduleEmails) {
      await loginAsClinicUser(page, email);
      await expect(page.getByRole("link", { name: "排班管理" })).toHaveCount(0);
      await page.goto("/schedule");
      await page.waitForURL("**/dashboard");

      expect(
        (
          await apiJsonFromPage(page, "/api/v1/schedule/rooms", {
            method: "POST",
            body: { name: "越權診間" },
          })
        ).status,
      ).toBe(403);
      expect(
        (
          await apiJsonFromPage(page, "/api/v1/schedule/shift-templates", {
            method: "POST",
            body: { name: "越權班", startTime: "12:00", endTime: "13:00" },
          })
        ).status,
      ).toBe(403);
      expect((await apiJsonFromPage(page, "/api/v1/schedule/weekly-templates")).status).toBe(403);
      expect(
        (
          await apiJsonFromPage(page, "/api/v1/schedule/sessions", {
            method: "POST",
            body: {
              sessionDate: today,
              roomId: targetRoomId,
              practitionerId: targetPractitionerId,
              shiftName: "越權診次",
              startTime: "15:00",
              endTime: "16:00",
            },
          })
        ).status,
      ).toBe(403);
      expect(
        (
          await apiJsonFromPage(page, `/api/v1/schedule/sessions/${targetSessionId}/substitute`, {
            method: "POST",
            body: { practitionerId: targetPractitionerId },
          })
        ).status,
      ).toBe(403);
      expect(
        (
          await apiJsonFromPage(page, `/api/v1/schedule/sessions/${targetSessionId}/suspend`, {
            method: "POST",
            body: { reason: "越權停診" },
          })
        ).status,
      ).toBe(403);
    }

    // 平台管理員（零臨床權限）直連 /schedule 導回 /platform 且 API 一律 403
    await loginAsPlatformAdmin(page);
    await page.goto("/schedule");
    await page.waitForURL("**/platform");
    expect((await apiJsonFromPage(page, "/api/v1/schedule/rooms")).status).toBe(403);
    expect(
      (
        await apiJsonFromPage(
          page,
          `/api/v1/schedule/sessions?startDate=${today}&endDate=${today}`,
        )
      ).status,
    ).toBe(403);
  });

  // 測試原因／保護點（TC-034、TC-064、02_02/D-02、D-08、D-10）：驗證軟停用「2 診」後新開診下拉自動隱藏且繞過前端直打回 400、
  // 昨日歷史「2 診」診次仍忠實顯示「2 診」不報錯，並於 /audit-logs 驗證代診與停診安全稽核留痕。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §開發與自測追蹤清單 T-03、T-10；測試案例.md TC-034
  test("TC-034：軟停用 2 診後新開診下拉隱藏、歷史診次仍顯示「2 診」不報錯，且稽核留存代診／停診軌跡", async ({
    page,
  }) => {
    const yesterday = getTaipeiDateIso(-1);
    const futureDate = getTaipeiDateIso(5);

    await loginAsClinicUser(page, "admin@medhub.local");
    await page.goto("/schedule");

    // 1. 取得 2 診 ID 供稍後測後端直打 400
    const roomsRes = await apiJsonFromPage(page, "/api/v1/schedule/rooms?includeInactive=true");
    const room2 = (roomsRes.body?.items as Array<Record<string, string>>).find(
      (r) => r.name === "2 診",
    );
    expect(room2).toBeTruthy();

    // 2. 於診間維護軟停用「2 診」
    await page.getByRole("tab", { name: "診間維護" }).click();
    await expect(page.getByRole("button", { name: /刪除/ })).toHaveCount(0);
    await page.getByTestId("room-toggle-2 診").click();
    await expect(page.getByTestId("rooms-notice")).toContainText("已停用診間「2 診」");

    // 3. 切回門診診次表：開診下拉不再出現「2 診」，但昨日歷史「2 診」診次仍忠實顯示「2 診」
    await page.getByRole("tab", { name: "門診診次表" }).click();
    const roomOptionsText = await page.locator("#session-create-room").textContent();
    expect(roomOptionsText).toContain("1 診");
    expect(roomOptionsText).not.toContain("2 診");

    await expect(page.getByTestId(`session-row-${yesterday}-2 診`)).toContainText("2 診");

    // 繞過前端直打停用診間開診必回 400 SCHEDULE_ROOM_INACTIVE
    const pracsRes = await apiJsonFromPage(page, "/api/v1/schedule/practitioners");
    const firstPracId = (pracsRes.body?.items as Array<Record<string, string>>)[0].id;
    const blockedRes = await apiJsonFromPage(page, "/api/v1/schedule/sessions", {
      method: "POST",
      body: {
        sessionDate: futureDate,
        roomId: room2?.id,
        practitionerId: firstPracId,
        shiftName: "繞過測試",
        startTime: "10:00",
        endTime: "11:00",
      },
    });
    expect(blockedRes.status).toBe(400);
    expect(blockedRes.body?.code).toBe("SCHEDULE_ROOM_INACTIVE");

    // 4. 進入 /audit-logs 驗證管理員可見整診代診與診次停診安全稽核紀錄（對齊 TC-064、02_02/D-08）
    await page.getByRole("link", { name: "安全稽核" }).click();
    await page.waitForURL("**/audit-logs");
    await expect(page.locator("tbody")).toContainText("整診代診更換當班主診人員");
    await expect(page.locator("tbody")).toContainText("門診診次停診");
  });
});
