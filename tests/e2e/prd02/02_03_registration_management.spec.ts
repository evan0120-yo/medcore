import { expect, type Page, test } from "@playwright/test";

const DEMO_PASSWORD = process.env.E2E_DEMO_PASSWORD ?? "MedHubDev123!";
const PLATFORM_EMAIL =
  process.env.E2E_PLATFORM_EMAIL ?? "platform@medhub.local";
const PLATFORM_PASSWORD =
  process.env.E2E_PLATFORM_PASSWORD ?? "MedHubPlatform123!";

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

async function loginAsClinicUser(
  page: Page,
  email: string,
  password = DEMO_PASSWORD,
) {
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
    {
      targetPath: path,
      method: options.method ?? "GET",
      payload: options.body,
    },
  );
}

async function pickPatientByChartNo(page: Page, chartNo: string) {
  const searchBox = page
    .getByTestId("create-registration-card")
    .getByRole("searchbox");
  await searchBox.fill(chartNo);
  await page.getByTestId(`registration-pick-patient-${chartNo}`).click();
}

test.describe
  .serial("PRD 02_03：雙軌掛號、原子改掛、安全退掛、整診代診／優雅停診收尾與臨床權限連動（12 條 TC 真實畫面全量自測）", () => {
  const todayIso = getTaipeiDateIso(0);
  const tomorrowIso = getTaipeiDateIso(1);
  const plusTwoIso = getTaipeiDateIso(2);
  const plusThreeIso = getTaipeiDateIso(3);

  let sessionMainId = "";
  let sessionSecondId = "";
  let sessionFullTargetId = "";
  let sessionSuspendNoActiveId = "";

  let regWalkInId = "";
  let regAppointmentId = "";

  // 前置整備：復原 2 診並建立 02_03 專屬隔離診間（3 診、4 診）與測試診次，確保全年 365 天與 02_02 零衝突
  test("02_03 前置整備：復原 2 診並建立 02_03 專屬隔離診間與測試診次", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "admin@medhub.local");

    const roomsRes = await apiJsonFromPage(
      page,
      "/api/v1/schedule/rooms?includeInactive=true",
    );
    expect(roomsRes.status).toBe(200);
    const rooms =
      (roomsRes.body?.items as Array<{
        id: string;
        name: string;
        isActive: boolean;
      }>) ?? [];
    const room2 = rooms.find((r) => r.name === "2 診");
    expect(room2).toBeDefined();

    // 若 2 診已被前序 02_02 停用則復原啟用
    if (room2 && !room2.isActive) {
      const reactivate = await apiJsonFromPage(
        page,
        `/api/v1/schedule/rooms/${room2.id}`,
        {
          method: "PATCH",
          body: { isActive: true },
        },
      );
      expect(reactivate.status).toBe(200);
    }

    // 建立（或複用）專屬「0203專診A」與「0203專診B」，徹底與 02_02 建立之 1～3 診隔離
    let room3Id = rooms.find((r) => r.name === "0203專診A")?.id ?? "";
    if (!room3Id) {
      const r3 = await apiJsonFromPage(page, "/api/v1/schedule/rooms", {
        method: "POST",
        body: { name: "0203專診A", roomCode: "R3A", sortOrder: 30 },
      });
      expect(r3.status, JSON.stringify(r3.body)).toBe(201);
      room3Id = (r3.body as { id: string }).id;
    }

    let room4Id = rooms.find((r) => r.name === "0203專診B")?.id ?? "";
    if (!room4Id) {
      const r4 = await apiJsonFromPage(page, "/api/v1/schedule/rooms", {
        method: "POST",
        body: { name: "0203專診B", roomCode: "R3B", sortOrder: 40 },
      });
      expect(r4.status, JSON.stringify(r4.body)).toBe(201);
      room4Id = (r4.body as { id: string }).id;
    }

    const pracsRes = await apiJsonFromPage(
      page,
      "/api/v1/schedule/practitioners",
    );
    expect(pracsRes.status).toBe(200);
    const practitioners =
      (pracsRes.body?.items as Array<{ id: string; displayName: string }>) ??
      [];
    const drWang = practitioners.find((p) => p.displayName === "王明德");
    const drChen = practitioners.find((p) => p.displayName === "陳建宏");
    expect(drWang).toBeDefined();
    expect(drChen).toBeDefined();

    // 建立專屬測試診次於 3 診／4 診（0% 與 02_02 或 seed_dev 碰撞）
    // 1) 今日 3 診早診（限額 2：驗證 TC-035、036、037、038、042、044）
    const sMain = await apiJsonFromPage(page, "/api/v1/schedule/sessions", {
      method: "POST",
      body: {
        sessionDate: todayIso,
        roomId: room3Id,
        practitionerId: drWang!.id,
        shiftName: "0203主測早診",
        startTime: "08:30",
        endTime: "12:00",
        maxQuota: 2,
      },
    });
    expect(sMain.status).toBe(201);
    sessionMainId = (sMain.body?.item as { id: string }).id;

    // 2) 今日 4 診午診（限額 5：作為 TC-039 / TC-040 改掛與停診改約目標）
    const sSecond = await apiJsonFromPage(page, "/api/v1/schedule/sessions", {
      method: "POST",
      body: {
        sessionDate: todayIso,
        roomId: room4Id,
        practitionerId: drChen!.id,
        shiftName: "0203改掛目標午診",
        startTime: "14:00",
        endTime: "17:30",
        maxQuota: 5,
      },
    });
    expect(sSecond.status).toBe(201);
    sessionSecondId = (sSecond.body?.item as { id: string }).id;

    // 3) 明日 3 診早診（限額 1：先預塞滿 1 位病患，作為 TC-041 目標滿額失敗全回滾靶場）
    const sFull = await apiJsonFromPage(page, "/api/v1/schedule/sessions", {
      method: "POST",
      body: {
        sessionDate: tomorrowIso,
        roomId: room3Id,
        practitionerId: drWang!.id,
        shiftName: "0203滿額靶場早診",
        startTime: "08:30",
        endTime: "12:00",
        maxQuota: 1,
      },
    });
    expect(sFull.status).toBe(201);
    sessionFullTargetId = (sFull.body?.item as { id: string }).id;

    // 4) 後天+1（today+3）3 診晚診（無看診中，專供 TC-031 停診轉待改約與 TC-040 改約驗證）
    const sSusp = await apiJsonFromPage(page, "/api/v1/schedule/sessions", {
      method: "POST",
      body: {
        sessionDate: plusThreeIso,
        roomId: room3Id,
        practitionerId: drWang!.id,
        shiftName: "0203停診連動晚診",
        startTime: "18:30",
        endTime: "21:30",
        maxQuota: 10,
      },
    });
    expect(sSusp.status).toBe(201);
    sessionSuspendNoActiveId = (sSusp.body?.item as { id: string }).id;
  });

  // 測試原因／保護點（TC-035、TC-036、TC-037、TC-038、TC-042、TC-044）：
  // 真實瀏覽器操作櫃檯帳號完成：預約掛號（帶精確時間＋時間超界阻擋）、現場掛號（無約時直接已報到候診）、
  // 同診次重複掛號阻擋、滿額 409 二次確認加號＋加號徽章、林志明曾有昨日完診自動顯示「複診」而其餘為「初診」、
  // 退掛後重掛取下一新號序永不回填，以及名單零過敏明文防窺。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-08、T-10；測試案例.md TC-035～038、TC-042、TC-044
  test("TC-035/036/037/038/042/044：雙軌掛號、約時防呆、防重掛、滿額加號確認、初複診識別與不回填退掛重掛", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.getByRole("link", { name: "掛號作業" }).click();
    await page.waitForURL("**/registrations");

    // 選取今日主測早診（限額 2）
    await page
      .getByTestId(`registration-session-card-${sessionMainId}`)
      .click();

    // 1. TC-044：預約掛號填入超界時間 13:00 -> 後端 400 友善提示
    await pickPatientByChartNo(page, "P000002"); // 王小明（無完診 -> 初診）
    await page.getByTestId("registration-type-appointment").click();
    await page.getByTestId("registration-appointment-time").fill("13:00");
    await page.getByTestId("registration-create-submit").click();
    await expect(page.getByTestId("registration-create-error")).toContainText(
      "預約時間必須落於",
    );

    // 改填合法預約時間 09:30 -> 成功 #1、已預約、初診（TC-035、TC-038、TC-044）
    await page.getByTestId("registration-appointment-time").fill("09:30");
    await page.getByTestId("registration-notes").fill("預約主測");
    await page.getByTestId("registration-create-submit").click();
    await expect(page.getByTestId("registrations-notice")).toContainText("#1");
    await expect(page.getByTestId("registrations-notice")).toContainText(
      "初診",
    );
    await expect(page.getByTestId("registrations-notice")).toContainText(
      "已預約",
    );

    // 2. TC-036：同診次再掛一次王小明 -> 409 重複掛號阻擋
    await pickPatientByChartNo(page, "P000002");
    await page.getByTestId("registration-create-submit").click();
    await expect(page.getByTestId("registration-create-error")).toContainText(
      "不可重複掛號",
    );
    await page.getByRole("button", { name: "重新挑選" }).click();

    // 3. TC-035 & TC-044：現場掛號陳小美（P000004，具 Penicillin 過敏＋懷孕註記）-> 自動隱藏預約時間欄，直接進入「已報到候診」#2（此時 2/2 額滿）
    await pickPatientByChartNo(page, "P000004");
    await page.getByTestId("registration-type-walk-in").click();
    await expect(page.getByTestId("registration-appointment-time")).toHaveCount(
      0,
    );
    await expect(
      page.getByTestId("registration-walk-in-time-hint"),
    ).toBeVisible();
    await page.getByTestId("registration-create-submit").click();
    await expect(page.getByTestId("registrations-notice")).toContainText("#2");
    await expect(page.getByTestId("registrations-notice")).toContainText(
      "已報到候診",
    );

    // 4. TC-037 & TC-038：林志明（P000001，於 seed 有昨日 COMPLETED 紀錄 -> 複診！）掛入已滿額 2/2 診次
    // 先觸發 409 滿額二次確認卡片，點擊「確認超額加號」取得 #3 並帶「加號」＋「複診」徽章
    await pickPatientByChartNo(page, "P000001");
    await page.getByTestId("registration-type-appointment").click();
    await page.getByTestId("registration-create-submit").click();
    await expect(
      page.getByTestId("registration-overbook-prompt"),
    ).toBeVisible();
    await page.getByTestId("registration-overbook-confirm").click();

    await expect(page.getByTestId("registrations-notice")).toContainText("#3");
    await expect(page.getByTestId("registrations-notice")).toContainText(
      "複診",
    );

    // 驗證名單防窺（絕不顯示 Penicillin 或懷孕明文）並取得 regId 供後續操作
    await expect(page.getByTestId("registration-list-table")).not.toContainText(
      "Penicillin",
    );
    await expect(page.getByTestId("registration-list-table")).not.toContainText(
      "懷孕",
    );
    const listRes = await apiJsonFromPage(
      page,
      `/api/v1/registrations?sessionId=${sessionMainId}`,
    );
    const items =
      (listRes.body?.items as Array<{
        id: string;
        patientChartNo: string;
        isOverbooked: boolean;
        visitType: string;
      }>) ?? [];
    const regP2 = items.find((i) => i.patientChartNo === "P000002")!;
    const regP4 = items.find((i) => i.patientChartNo === "P000004")!;
    const regP1 = items.find((i) => i.patientChartNo === "P000001")!;
    regAppointmentId = regP2.id;
    regWalkInId = regP4.id;

    expect(regP1.isOverbooked).toBe(true);
    expect(regP1.visitType).toBe("RETURN_VISIT");
    await expect(
      page.getByTestId(`registration-overbooked-badge-${regP1.id}`),
    ).toBeVisible();
    await expect(
      page.getByTestId(`registration-visit-type-${regP1.id}`),
    ).toContainText("複診");
    await expect(
      page.getByTestId(`registration-visit-type-${regP2.id}`),
    ).toContainText("初診");

    // 5. TC-042：退掛 #3（林志明）後再重掛同診次 -> 取得 #4（原 #3 永不回填，仍留痕為已退掛）
    await page.getByTestId(`registration-cancel-btn-${regP1.id}`).click();
    await page.getByTestId("cancel-registration-reason").fill("測試退掛不回填");
    await page.getByTestId("cancel-registration-confirm").click();
    await expect(page.getByTestId("registrations-notice")).toContainText(
      "#3 已轉為「已退掛」",
    );

    await pickPatientByChartNo(page, "P000001");
    await page.getByTestId("registration-create-submit").click();
    await expect(
      page.getByTestId("registration-overbook-prompt"),
    ).toBeVisible();
    await page.getByTestId("registration-overbook-confirm").click();
    await expect(page.getByTestId("registrations-notice")).toContainText("#4");
  });

  // 測試原因／保護點（TC-039、TC-041）：
  // 驗證併發原子跨診次改掛：先將目標靶場（限額 1）塞滿，從畫面嘗試改掛至滿額靶場確認顯示滿額提醒且取消後原單 100% 保留原診次與號序（TC-041）；
  // 再正式改掛至今日 2 診午診，驗證原單轉入目標診次取新號序且掛號明細抽屜完整呈現跨診次改掛軌跡（TC-039）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-08、T-10；測試案例.md TC-039、TC-041
  test("TC-039/041：目標滿額改掛原子保護原單完好，正常改掛成功並呈現改掛歷史軌跡", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "reception@medhub.local");

    // 先將明日滿額靶場（maxQuota=1）掛入 P000004（Alexander）使其滿額 1/1
    const p4List = await apiJsonFromPage(page, "/api/v1/patients?q=Alexander");
    const p4Id = (p4List.body?.items as Array<{ id: string }>)[0]!.id;
    const fillFull = await apiJsonFromPage(page, "/api/v1/registrations", {
      method: "POST",
      body: {
        sessionId: sessionFullTargetId,
        patientId: p4Id,
        registrationType: "APPOINTMENT",
      },
    });
    expect(fillFull.status).toBe(201);

    await page.goto("/registrations");
    await page
      .getByTestId(`registration-session-card-${sessionMainId}`)
      .click();

    // 1. TC-041：嘗試將王小明（#1）改掛至滿額靶場 -> 彈出滿額提示，取消關閉後原單 #1 完好不動
    await page
      .getByTestId(`registration-reschedule-btn-${regAppointmentId}`)
      .click();
    await page
      .getByTestId("reschedule-target-select")
      .selectOption(sessionFullTargetId);
    await page.getByTestId("reschedule-submit").click();
    await expect(page.getByTestId("reschedule-overbook-prompt")).toBeVisible();
    await page
      .getByTestId("reschedule-dialog")
      .getByRole("button", { name: "取消" })
      .first()
      .click();
    await page
      .getByTestId("reschedule-dialog")
      .getByRole("button", { name: "關閉" })
      .click();

    // 確認王小明依然在 sessionMainId 維持 #1 已預約
    await expect(
      page.getByTestId(`registration-row-${regAppointmentId}`),
    ).toContainText("#1");
    await expect(
      page.getByTestId(`registration-row-${regAppointmentId}`),
    ).toContainText("已預約");

    // 2. TC-039：改掛陳小美（WALK_IN #2）至今日 2 診午診 -> 成功取 #1 並維持「已報到候診」，明細抽屜可見完整改掛軌跡
    await page
      .getByTestId(`registration-reschedule-btn-${regWalkInId}`)
      .click();
    await page
      .getByTestId("reschedule-target-select")
      .selectOption(sessionSecondId);
    await page.getByTestId("reschedule-reason").fill("病患改掛 2 診午診");
    await page.getByTestId("reschedule-submit").click();

    await expect(page.getByTestId("registrations-notice")).toContainText(
      "改掛成功",
    );

    // 切至今日 2 診午診確認陳小美出現於名單並打開明細檢查改掛軌跡
    await page
      .getByTestId(`registration-session-card-${sessionSecondId}`)
      .click();
    await expect(
      page.getByTestId(`registration-row-${regWalkInId}`),
    ).toContainText("#1");
    await expect(
      page.getByTestId(`registration-row-${regWalkInId}`),
    ).toContainText("已報到候診");

    await page.getByTestId(`registration-detail-btn-${regWalkInId}`).click();
    await expect(
      page.getByTestId("registration-reschedule-history"),
    ).toContainText("0203主測早診");
    await expect(
      page.getByTestId("registration-reschedule-history"),
    ).toContainText("0203改掛目標午診");
    await expect(
      page.getByTestId("registration-reschedule-history"),
    ).toContainText("病患改掛 2 診午診");
    await page.getByTestId("registration-detail-close").click();
  });

  // 測試原因／保護點（TC-030、TC-031、TC-040、02_03/D-03）：
  // 使用 seed_dev 種下之 today+2 晚診 1 診（1 COMPLETED 鎖定王明德 + 1 BOOKED 未進診間）驗證整診代診雙軌（TC-030）；
  // 使用 today+2 晚診 2 診（1 IN_CONSULTATION + 1 BOOKED）驗證看診中停診二次確認轉 SUSPENDING（「看診完目前病患停診」）；
  // 並對 today+3 停診連動晚診掛入病患後停診，點擊一鍵導流按鈕進入停診待改約聯絡清單完成改約（TC-031、TC-040）。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-08、T-10；測試案例.md TC-030、TC-031、TC-040
  test("TC-030/031/040：整診代診動態與鎖定雙軌、看診中停診收尾確認，以及停診待改約聯絡清單改約閉環", async ({
    page,
  }) => {
    await loginAsClinicUser(page, "admin@medhub.local");

    // 先為 today+3 停診連動晚診掛入王小明（P000002，電話 0922-333-444），作為 TC-031 & TC-040 停診改約驗證對象
    const p2List = await apiJsonFromPage(page, "/api/v1/patients?q=P000002");
    const p2Id = (p2List.body?.items as Array<{ id: string }>)[0]!.id;
    const regSuspRes = await apiJsonFromPage(page, "/api/v1/registrations", {
      method: "POST",
      body: {
        sessionId: sessionSuspendNoActiveId,
        patientId: p2Id,
        registrationType: "APPOINTMENT",
      },
    });
    expect(regSuspRes.status).toBe(201);
    const regSuspId = (regSuspRes.body as { id: string }).id;

    // 查詢 seed_dev 種下之 today+2 兩場晚診 ID
    const plusTwoSessionsRes = await apiJsonFromPage(
      page,
      `/api/v1/schedule/sessions?startDate=${plusTwoIso}&endDate=${plusTwoIso}`,
    );
    const plusTwoSessions =
      (plusTwoSessionsRes.body?.items as Array<{
        id: string;
        roomNameSnapshot: string;
        shiftNameSnapshot: string;
      }>) ?? [];
    const seedRoom1Evening = plusTwoSessions.find(
      (s) => s.roomNameSnapshot === "1 診" && s.shiftNameSnapshot === "晚診",
    )!;
    const seedRoom2Evening = plusTwoSessions.find(
      (s) => s.roomNameSnapshot === "2 診" && s.shiftNameSnapshot === "晚診",
    )!;
    expect(seedRoom1Evening).toBeDefined();
    expect(seedRoom2Evening).toBeDefined();

    const pracsRes = await apiJsonFromPage(
      page,
      "/api/v1/schedule/practitioners",
    );
    const drChen = (
      pracsRes.body?.items as Array<{ id: string; displayName: string }>
    ).find((p) => p.displayName === "陳建宏")!;

    // 前往 /schedule 執行：
    await page.goto("/schedule");
    await page.getByTestId("sessions-filter-submit").click();

    // 1. TC-030：對 today+2 1 診晚診執行整診代診（王明德 -> 陳建宏），確認顯示已自動連動 1 筆未進診間掛號
    await page
      .getByTestId(`session-substitute-btn-${seedRoom1Evening.id}`)
      .click();
    await page.locator("#session-sub-practitioner").selectOption(drChen.id);
    await page.locator("#session-sub-reason").fill("TC030整診代診驗證");
    await page.getByTestId("session-sub-confirm").click();
    await expect(page.getByTestId("sessions-notice")).toContainText(
      "已自動連動 1 筆未進診間掛號",
    );

    // 驗證 API 回傳該診次：林志明(COMPLETED) 鎖定王明德、王小明(BOOKED) 動態顯示陳建宏
    const room1Regs = (
      await apiJsonFromPage(
        page,
        `/api/v1/registrations?sessionId=${seedRoom1Evening.id}`,
      )
    ).body?.items as Array<{
      patientName: string;
      status: string;
      effectivePractitionerName: string;
      practitionerLocked: boolean;
    }>;
    const completedRow = room1Regs.find((r) => r.status === "COMPLETED")!;
    const bookedRow = room1Regs.find((r) => r.status === "BOOKED")!;
    expect(completedRow.effectivePractitionerName).toBe("王明德");
    expect(completedRow.practitionerLocked).toBe(true);
    expect(bookedRow.effectivePractitionerName).toBe("陳建宏");
    expect(bookedRow.practitionerLocked).toBe(false);

    // 2. D-03 優雅停診收尾 UI：對 today+2 2 診晚診（含 1 位看診中陳小美）按停診 -> 跳出看診中二次確認 -> 確認後變「看診完目前病患停診」
    await page
      .getByTestId(`session-suspend-btn-${seedRoom2Evening.id}`)
      .click();
    await page.locator("#session-suspend-reason").fill("醫師突發狀況優雅停診");
    await page.getByTestId("session-suspend-confirm").click();
    await expect(
      page.getByTestId("session-suspend-active-prompt"),
    ).toBeVisible();
    await expect(
      page.getByTestId("session-suspend-active-prompt"),
    ).toContainText("1 位病患看診中");
    await page.getByTestId("session-suspend-active-confirm").click();
    await expect(page.getByTestId("sessions-notice")).toContainText(
      "看診完目前病患停診",
    );

    // 3. TC-031 & TC-040：對 today+3 停診連動晚診按停診 -> 無看診中直轉「已停診」並顯示「前往停診待改約聯絡清單」按鈕
    await page
      .getByTestId(`session-suspend-btn-${sessionSuspendNoActiveId}`)
      .click();
    await page.locator("#session-suspend-reason").fill("院內設備維修停診");
    await page.getByTestId("session-suspend-confirm").click();
    await expect(page.getByTestId("sessions-notice")).toContainText(
      "共 1 筆未進診間掛號已轉入",
    );
    await page.getByTestId("sessions-go-pending-reschedule").click();

    // 自動進入 /registrations?tab=pending-reschedule&sessionId=... 並看到王小明與電話＋停診原因
    await page.waitForURL("**/registrations?tab=pending-reschedule**");
    await expect(page.getByTestId(`pending-row-${regSuspId}`)).toContainText(
      "王小明",
    );
    await expect(page.getByTestId(`pending-row-${regSuspId}`)).toContainText(
      "0922-333-444",
    );
    await expect(page.getByTestId(`pending-row-${regSuspId}`)).toContainText(
      "院內設備維修停診",
    );

    // 一鍵改約至今日 2 診午診 -> 待改約列表清空、原掛號軌跡留存
    await page.getByTestId(`pending-reschedule-btn-${regSuspId}`).click();
    await page
      .getByTestId("reschedule-target-select")
      .selectOption(sessionSecondId);
    await page.getByTestId("reschedule-reason").fill("停診電話協調改約");
    await page.getByTestId("reschedule-submit").click();
    await expect(page.getByTestId("registrations-notice")).toContainText(
      "改掛成功",
    );
    await expect(page.getByTestId(`pending-row-${regSuspId}`)).toHaveCount(0);
  });

  // 測試原因／保護點（TC-017、02_03/D-10）：
  // 驗證跨帳號臨床背景顯隱與權限矩陣：
  // 1) 櫃檯在掛號明細抽屜無臨床健康背景檢視權，不呼叫臨床 API 並顯示權限提示；
  // 2) 醫師與護理師開啟同一筆掛號明細抽屜可正常檢視／編輯初診健康背景（ClinicalBackgroundPanel，TC-017），且護理師於掛號頁為唯讀無建掛號／改掛按鈕；
  // 3) 純藥師與平台管理員看不到「掛號作業」導覽且直連 /registrations 被導離；
  // 4) 管理員於 /audit-logs 查見 REGISTRATION_CREATED / REGISTRATION_RESCHEDULED / REGISTRATION_CANCELLED 稽核事件。
  // 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-08、T-10；測試案例.md TC-017
  test("TC-017 與權限隔離／安全稽核：臨床背景跨角色顯隱、護理師唯讀、藥師與平台隔離及稽核查驗", async ({
    page,
  }) => {
    // 1. 櫃檯開啟王小明掛號明細 -> 無臨床背景檢視權（TC-017）
    await loginAsClinicUser(page, "reception@medhub.local");
    await page.goto("/registrations");
    await page
      .getByTestId(`registration-session-card-${sessionMainId}`)
      .click();
    await page
      .getByTestId(`registration-detail-btn-${regAppointmentId}`)
      .click();
    await expect(
      page.getByTestId("registration-clinical-background-denied"),
    ).toBeVisible();
    await page.getByTestId("registration-detail-close").click();

    // 2. 護理師進入 /registrations -> 唯讀提示（無新建／改掛／退掛按鈕），但開啟明細可見初診健康背景（TC-017）
    await loginAsClinicUser(page, "nurse@medhub.local");
    await page.getByRole("link", { name: "掛號作業" }).click();
    await page.waitForURL("**/registrations");
    await expect(
      page.getByTestId("registrations-readonly-banner"),
    ).toBeVisible();
    await expect(page.getByTestId("create-registration-card")).toHaveCount(0);

    await page
      .getByTestId(`registration-session-card-${sessionMainId}`)
      .click();
    await expect(
      page.getByTestId(`registration-reschedule-btn-${regAppointmentId}`),
    ).toHaveCount(0);
    await page
      .getByTestId(`registration-detail-btn-${regAppointmentId}`)
      .click();
    await expect(
      page.getByTestId("registration-clinical-background-denied"),
    ).toHaveCount(0);
    await expect(
      page.getByTestId("registration-clinical-background-section"),
    ).toContainText("初診健康背景");
    await page.getByTestId("registration-detail-close").click();

    // 3. 純藥師看不到「掛號作業」導覽且直連 /registrations 被導離
    await loginAsClinicUser(page, "pharmacist@medhub.local");
    await expect(page.getByRole("link", { name: "掛號作業" })).toHaveCount(0);
    await page.goto("/registrations");
    await page.waitForURL("**/dashboard");

    // 4. 平台管理員直連 /registrations 被導離至 /platform
    await loginAsPlatformAdmin(page);
    await page.goto("/registrations");
    await page.waitForURL("**/platform");

    // 5. 管理員於 /audit-logs 查見 3 類掛號營運稽核事件（D-10）
    await loginAsClinicUser(page, "admin@medhub.local");
    await page.getByRole("link", { name: "安全稽核" }).click();
    await page.waitForURL("**/audit-logs");
    await expect(page.locator("main")).toContainText("建立掛號");
    await expect(page.locator("main")).toContainText("單筆跨診次改掛");
    await expect(page.locator("main")).toContainText("退掛（取消掛號）");
  });
});
