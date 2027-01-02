from datetime import date, timedelta
from uuid import UUID

from httpx import ASGITransport, AsyncClient

from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.modules.schedule.enums.schedule_enums import SessionStatus
from tests.integration.auth_test_harness import (
    CSRF_HEADERS,
    AuthIntegrationHarness,
    create_auth_integration_harness,
)


async def _login_client(
    harness: AuthIntegrationHarness,
    email: str,
    password: str,
    *,
    is_platform: bool = False,
) -> AsyncClient:
    client = AsyncClient(transport=ASGITransport(app=harness.app), base_url="http://testserver")
    endpoint = "/api/v1/platform/auth/login" if is_platform else "/api/v1/auth/login/password"
    resp = await client.post(
        endpoint,
        json={"email": email, "password": password},
        headers=CSRF_HEADERS,
    )
    assert resp.status_code == 200, resp.text
    return client


# 測試原因／保護點（TC-026、TC-027、TC-028、TC-032、TC-034、02_02/D-02～D-10）：
# 端對端驗證動態班別懶初始化與無限自訂、半開區間交錯偵測＋預設後班優先序高＋一鍵互換、改模板絕不破壞歷史診次（E11）、
# 多診間獨立開診、同診間重疊硬阻擋 409（含緊鄰 12:00 放行與停診後補開）、同主診人員跨多診間不阻擋僅附軟提示、
# 診間軟停用（下拉隱藏且繞過前端直打回 400、歷史診次仍顯示原診間名稱）、編輯名額清空（model_fields_set）、整診代診、停診與非 OPEN 狀態 409 防衛、以及安全稽核留痕。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §API #01～#18、§測試與驗收條件
async def test_schedule_rooms_shifts_and_sessions_full_lifecycle_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        owner_id = await harness.create_clinic_staff(
            email="owner.dr@clinic.tw",
            display_name="王明德",
            roles=[ClinicRole.CLINIC_OWNER, ClinicRole.DOCTOR],
            password="OwnerPassword123!",
        )
        admin_id = await harness.create_clinic_staff(
            email="admin@clinic.tw",
            display_name="林雅婷",
            roles=[ClinicRole.ADMIN],
            password="AdminPassword123!",
        )
        dr_b_id = await harness.create_clinic_staff(
            email="doctor.b@clinic.tw",
            display_name="陳建宏",
            roles=[ClinicRole.DOCTOR],
            password="DoctorPassword123!",
        )
        nurse_id = await harness.create_clinic_staff(
            email="nurse@clinic.tw",
            display_name="李怡君",
            roles=[ClinicRole.NURSE],
            password="NursePassword123!",
        )
        _ = admin_id

        admin = await _login_client(harness, "admin@clinic.tw", "AdminPassword123!")
        owner = await _login_client(harness, "owner.dr@clinic.tw", "OwnerPassword123!")
        try:
            # 1. TC-026：首次查詢班別自動冪等初始化早／午／晚三段預設範本，且無交錯
            shifts_resp = await admin.get("/api/v1/schedule/shift-templates")
            assert shifts_resp.status_code == 200
            shifts_body = shifts_resp.json()
            assert len(shifts_body["items"]) == 3
            assert [s["name"] for s in shifts_body["items"]] == ["早診", "午診", "晚診"]
            assert shifts_body["hasOverlaps"] is False
            assert shifts_body["overlapGroups"] == []
            morning_id = shifts_body["items"][0]["id"]

            # 2. TC-032：新增班別填倒掛時間 12:00-08:30 必回 400 SCHEDULE_INVALID_TIME_RANGE
            bad_shift = await admin.post(
                "/api/v1/schedule/shift-templates",
                json={"name": "無效班", "startTime": "12:00", "endTime": "08:30"},
                headers=CSRF_HEADERS,
            )
            assert bad_shift.status_code == 400
            assert bad_shift.json()["code"] == "SCHEDULE_INVALID_TIME_RANGE"

            # 3. 緊鄰班別 12:00-13:30 不算交錯（半開區間）
            adj_shift = await admin.post(
                "/api/v1/schedule/shift-templates",
                json={"name": "特約午間", "startTime": "12:00", "endTime": "13:30"},
                headers=CSRF_HEADERS,
            )
            assert adj_shift.status_code == 201
            assert adj_shift.json()["hasOverlaps"] is False
            custom_shift_id = adj_shift.json()["item"]["id"]

            # 4. D-03：新增真正與早診交錯之班別（11:45-13:00）未傳優先序 -> 自動給較高值 2（前 1 後 2）
            overlap_shift = await admin.post(
                "/api/v1/schedule/shift-templates",
                json={"name": "早午交接班", "startTime": "11:45", "endTime": "13:00"},
                headers=CSRF_HEADERS,
            )
            assert overlap_shift.status_code == 201
            overlap_body = overlap_shift.json()
            assert overlap_body["item"]["overlapPriority"] == 2
            assert overlap_body["hasOverlaps"] is True
            assert len(overlap_body["overlapGroups"]) == 1
            overlap_shift_id = overlap_body["item"]["id"]

            # 5. D-03：交錯組內不可給重複優先序（409），但可透過 PUT /overlap-priorities 一次原子互換 1 ↔ 2
            dup_prio = await admin.patch(
                f"/api/v1/schedule/shift-templates/{overlap_shift_id}",
                json={"overlapPriority": 1},
                headers=CSRF_HEADERS,
            )
            assert dup_prio.status_code == 409
            assert dup_prio.json()["code"] == "SCHEDULE_SHIFT_OVERLAP_PRIORITY_CONFLICT"

            swap_resp = await admin.put(
                "/api/v1/schedule/shift-templates/overlap-priorities",
                json={
                    "items": [
                        {"shiftTemplateId": morning_id, "overlapPriority": 3},
                        {"shiftTemplateId": overlap_shift_id, "overlapPriority": 2},
                        {"shiftTemplateId": custom_shift_id, "overlapPriority": 1},
                    ]
                },
                headers=CSRF_HEADERS,
            )
            assert swap_resp.status_code == 200
            swapped_map = {
                item["id"]: item["overlapPriority"] for item in swap_resp.json()["items"]
            }
            assert swapped_map[morning_id] == 3
            assert swapped_map[overlap_shift_id] == 2
            assert swapped_map[custom_shift_id] == 1

            # 軟停用交錯班與特約午間 -> hasOverlaps 回復 False，且直打停用班別開診回 400
            assert (
                await admin.patch(
                    f"/api/v1/schedule/shift-templates/{overlap_shift_id}",
                    json={"isActive": False},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            deact_custom = await admin.patch(
                f"/api/v1/schedule/shift-templates/{custom_shift_id}",
                json={"isActive": False},
                headers=CSRF_HEADERS,
            )
            assert deact_custom.status_code == 200
            assert deact_custom.json()["hasOverlaps"] is False

            # 6. TC-028：新增診間 1 診、2 診，同名撞啟用必回 409，無 DELETE 端點（405）
            r1_resp = await admin.post(
                "/api/v1/schedule/rooms",
                json={"name": "1 診", "roomCode": "R01", "sortOrder": 10},
                headers=CSRF_HEADERS,
            )
            assert r1_resp.status_code == 201
            room1_id = r1_resp.json()["id"]

            r2_resp = await admin.post(
                "/api/v1/schedule/rooms",
                json={"name": "2 診", "roomCode": "R02", "sortOrder": 20},
                headers=CSRF_HEADERS,
            )
            assert r2_resp.status_code == 201
            room2_id = r2_resp.json()["id"]

            assert (
                await admin.post(
                    "/api/v1/schedule/rooms",
                    json={"name": " 1 診 "},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 409
            assert (
                await admin.delete(f"/api/v1/schedule/rooms/{room1_id}", headers=CSRF_HEADERS)
            ).status_code == 405

            # 7. D-04：GET /practitioners 僅回傳具 ENCOUNTER_WRITE 資格之 2 位醫師（不含純護理師／管理員）
            prac_resp = await admin.get("/api/v1/schedule/practitioners")
            assert prac_resp.status_code == 200
            prac_ids = {item["id"] for item in prac_resp.json()["items"]}
            assert prac_ids == {str(owner_id), str(dr_b_id)}

            # 指派純護理師開診必回 400 SCHEDULE_PRACTITIONER_NOT_ELIGIBLE
            today = date.today()
            yesterday = today - timedelta(days=1)
            tomorrow = today + timedelta(days=1)
            bad_prac = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": today.isoformat(),
                    "roomId": room1_id,
                    "practitionerId": str(nurse_id),
                    "shiftTemplateId": morning_id,
                },
                headers=CSRF_HEADERS,
            )
            assert bad_prac.status_code == 400
            assert bad_prac.json()["code"] == "SCHEDULE_PRACTITIONER_NOT_ELIGIBLE"

            # 繞過前端傳入已停用班別模板必回 400 SCHEDULE_SHIFT_INACTIVE（D-10）
            bad_inactive_shift = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": today.isoformat(),
                    "roomId": room1_id,
                    "practitionerId": str(owner_id),
                    "shiftTemplateId": custom_shift_id,
                },
                headers=CSRF_HEADERS,
            )
            assert bad_inactive_shift.status_code == 400
            assert bad_inactive_shift.json()["code"] == "SCHEDULE_SHIFT_INACTIVE"

            # 8. TC-027（E11）：先建立昨日 1 診早診（08:30-12:00）與 2 診早診 -> 改早診模板為 09:00-12:30 -> 開明日早診
            yest_s1 = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": yesterday.isoformat(),
                    "roomId": room1_id,
                    "practitionerId": str(owner_id),
                    "shiftTemplateId": morning_id,
                    "maxQuota": 25,
                },
                headers=CSRF_HEADERS,
            )
            assert yest_s1.status_code == 201
            assert yest_s1.json()["item"]["startTime"] == "08:30"
            assert yest_s1.json()["item"]["endTime"] == "12:00"

            yest_s2 = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": yesterday.isoformat(),
                    "roomId": room2_id,
                    "practitionerId": str(dr_b_id),
                    "shiftTemplateId": morning_id,
                },
                headers=CSRF_HEADERS,
            )
            assert yest_s2.status_code == 201

            patch_morning = await admin.patch(
                f"/api/v1/schedule/shift-templates/{morning_id}",
                json={"startTime": "09:00", "endTime": "12:30"},
                headers=CSRF_HEADERS,
            )
            assert patch_morning.status_code == 200

            tom_s1 = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": tomorrow.isoformat(),
                    "roomId": room1_id,
                    "practitionerId": str(owner_id),
                    "shiftTemplateId": morning_id,
                    "maxQuota": 20,
                },
                headers=CSRF_HEADERS,
            )
            assert tom_s1.status_code == 201
            tom_s1_id = tom_s1.json()["item"]["id"]
            assert tom_s1.json()["item"]["startTime"] == "09:00"
            assert tom_s1.json()["item"]["endTime"] == "12:30"

            # 驗證昨日歷史診次時間快照完全不受影響
            hist_check = await admin.get(
                "/api/v1/schedule/sessions",
                params={"startDate": yesterday.isoformat(), "endDate": yesterday.isoformat()},
            )
            assert hist_check.status_code == 200
            for item in hist_check.json()["items"]:
                assert item["startTime"] == "08:30"
                assert item["endTime"] == "12:00"

            # 9. TC-032 + D-05：同診間重疊硬阻擋 409；緊鄰 12:30-15:00 放行；同醫師跨 2 診絕不擋但回軟提示！
            room_conflict = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": tomorrow.isoformat(),
                    "roomId": room1_id,
                    "practitionerId": str(dr_b_id),
                    "shiftName": "加開早診",
                    "startTime": "10:00",
                    "endTime": "11:00",
                },
                headers=CSRF_HEADERS,
            )
            assert room_conflict.status_code == 409
            assert room_conflict.json()["code"] == "SCHEDULE_ROOM_TIME_CONFLICT"

            tight_session = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": tomorrow.isoformat(),
                    "roomId": room1_id,
                    "practitionerId": str(dr_b_id),
                    "shiftName": "緊鄰特診",
                    "startTime": "12:30",
                    "endTime": "14:00",
                },
                headers=CSRF_HEADERS,
            )
            assert tight_session.status_code == 201

            # 同主診（owner_id）同時段跨開 2 診：成功建立 201 並附 practitionerOverlapWarnings
            same_dr_multi_room = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": tomorrow.isoformat(),
                    "roomId": room2_id,
                    "practitionerId": str(owner_id),
                    "shiftTemplateId": morning_id,
                    "maxQuota": 15,
                },
                headers=CSRF_HEADERS,
            )
            assert same_dr_multi_room.status_code == 201
            multi_body = same_dr_multi_room.json()
            assert len(multi_body["practitionerOverlapWarnings"]) == 1
            assert multi_body["practitionerOverlapWarnings"][0]["conflictingRoomName"] == "1 診"

            # 10. D-07：編輯診次名額（支援 null 改不限額）、整診代診、停診後釋放同診間重開、與非 OPEN 狀態 409 防衛
            clear_quota = await admin.patch(
                f"/api/v1/schedule/sessions/{tom_s1_id}",
                json={"maxQuota": None, "notes": "改為現場不限額"},
                headers=CSRF_HEADERS,
            )
            assert clear_quota.status_code == 200
            assert clear_quota.json()["maxQuota"] is None
            assert clear_quota.json()["notes"] == "改為現場不限額"

            sub_resp = await admin.post(
                f"/api/v1/schedule/sessions/{tom_s1_id}/substitute",
                json={"practitionerId": str(dr_b_id), "reason": "原醫師公假由陳醫師代診"},
                headers=CSRF_HEADERS,
            )
            assert sub_resp.status_code == 200
            assert sub_resp.json()["item"]["practitionerId"] == str(dr_b_id)
            assert sub_resp.json()["item"]["practitionerNameSnapshot"] == "陳建宏"

            suspend_resp = await admin.post(
                f"/api/v1/schedule/sessions/{tom_s1_id}/suspend",
                json={"reason": "臨時院務停診"},
                headers=CSRF_HEADERS,
            )
            assert suspend_resp.status_code == 200
            suspend_body = suspend_resp.json()
            assert suspend_body["item"]["status"] == "SUSPENDED"
            assert suspend_body["item"]["suspendReason"] == "臨時院務停診"
            assert suspend_body["affectedRegistrationCount"] == 0
            assert suspend_body["inConsultationCount"] == 0

            # 已停診禁編輯／代診／重複停診（409 SCHEDULE_SESSION_SUSPENDED）
            assert (
                await admin.patch(
                    f"/api/v1/schedule/sessions/{tom_s1_id}",
                    json={"maxQuota": 10},
                    headers=CSRF_HEADERS,
                )
            ).json()["code"] == "SCHEDULE_SESSION_SUSPENDED"
            assert (
                await admin.post(
                    f"/api/v1/schedule/sessions/{tom_s1_id}/substitute",
                    json={"practitionerId": str(owner_id)},
                    headers=CSRF_HEADERS,
                )
            ).json()["code"] == "SCHEDULE_SESSION_SUSPENDED"
            assert (
                await admin.post(
                    f"/api/v1/schedule/sessions/{tom_s1_id}/suspend",
                    json={"reason": "重複停診"},
                    headers=CSRF_HEADERS,
                )
            ).json()["code"] == "SCHEDULE_SESSION_SUSPENDED"

            # 停診後釋放 Partial EXCLUDE 排他鎖：原時段 1 診可順利補開新診
            reopen_resp = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": tomorrow.isoformat(),
                    "roomId": room1_id,
                    "practitionerId": str(owner_id),
                    "shiftTemplateId": morning_id,
                },
                headers=CSRF_HEADERS,
            )
            assert reopen_resp.status_code == 201
            reopen_id = reopen_resp.json()["item"]["id"]

            # 驗證 CLOSED_FOR_NEW 狀態防衛（409 SCHEDULE_SESSION_CLOSED）
            await harness.set_session_status(UUID(reopen_id), SessionStatus.CLOSED_FOR_NEW)
            closed_patch = await admin.patch(
                f"/api/v1/schedule/sessions/{reopen_id}",
                json={"maxQuota": 10},
                headers=CSRF_HEADERS,
            )
            assert closed_patch.status_code == 409
            assert closed_patch.json()["code"] == "SCHEDULE_SESSION_CLOSED"

            # 11. TC-034：軟停用 2 診 -> includeInactive=false 下拉隱藏、直打建診回 400、歷史診次仍顯示「2 診」
            assert (
                await admin.patch(
                    f"/api/v1/schedule/rooms/{room2_id}",
                    json={"isActive": False},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            active_rooms = await admin.get(
                "/api/v1/schedule/rooms", params={"includeInactive": "false"}
            )
            assert [r["name"] for r in active_rooms.json()["items"]] == ["1 診"]

            blocked_room = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": (tomorrow + timedelta(days=1)).isoformat(),
                    "roomId": room2_id,
                    "practitionerId": str(owner_id),
                    "shiftTemplateId": morning_id,
                },
                headers=CSRF_HEADERS,
            )
            assert blocked_room.status_code == 400
            assert blocked_room.json()["code"] == "SCHEDULE_ROOM_INACTIVE"

            hist_room2 = await admin.get(
                "/api/v1/schedule/sessions",
                params={"startDate": yesterday.isoformat(), "endDate": yesterday.isoformat()},
            )
            assert "2 診" in [item["roomNameSnapshot"] for item in hist_room2.json()["items"]]

            # 12. D-10：GET /sessions 超過 90 天必回 400 SCHEDULE_DATE_RANGE_INVALID
            bad_range = await admin.get(
                "/api/v1/schedule/sessions",
                params={
                    "startDate": today.isoformat(),
                    "endDate": (today + timedelta(days=95)).isoformat(),
                },
            )
            assert bad_range.status_code == 400
            assert bad_range.json()["code"] == "SCHEDULE_DATE_RANGE_INVALID"

            # 13. TC-064：安全稽核查得排班操作（且管理員與負責人皆可見一般排班營運稽核）
            audit_resp = await owner.get("/api/v1/audit-logs", params={"pageSize": 50})
            assert audit_resp.status_code == 200
            event_types = {row["eventType"] for row in audit_resp.json()["items"]}
            assert {
                "SCHEDULE_ROOM_CREATED",
                "SCHEDULE_ROOM_UPDATED",
                "SCHEDULE_SHIFT_TEMPLATE_CREATED",
                "SCHEDULE_SHIFT_TEMPLATE_UPDATED",
                "SCHEDULE_SESSION_CREATED",
                "SCHEDULE_SESSION_UPDATED",
                "SCHEDULE_SESSION_SUBSTITUTED",
                "SCHEDULE_SESSION_SUSPENDED",
            }.issubset(event_types)
        finally:
            await admin.aclose()
            await owner.aclose()
    finally:
        await harness.close()


# 測試原因／保護點（TC-029、02_02/D-06、D-10）：驗證每週固定門診表範本 CRUD、一鍵套用產生下週診次、重複套用安全冪等跳過重疊、
# 關聯停用時優雅跳過（skippedInactiveCount）與 hasInactiveReference 警示、以及刪除週表範本不破壞既有診次（ON DELETE SET NULL）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §API #09～#13、§關鍵流程與狀態機 #4
async def test_weekly_templates_crud_and_idempotent_apply_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        dr_a_id = await harness.create_clinic_staff(
            email="dr.a@clinic.tw",
            display_name="王明德",
            roles=[ClinicRole.CLINIC_OWNER, ClinicRole.DOCTOR],
            password="OwnerPassword123!",
        )
        dr_b_id = await harness.create_clinic_staff(
            email="dr.b@clinic.tw",
            display_name="陳建宏",
            roles=[ClinicRole.DOCTOR],
            password="DoctorPassword123!",
        )
        admin_id = await harness.create_clinic_staff(
            email="admin@clinic.tw",
            display_name="林雅婷",
            roles=[ClinicRole.ADMIN],
            password="AdminPassword123!",
        )
        _ = admin_id
        admin = await _login_client(harness, "admin@clinic.tw", "AdminPassword123!")
        try:
            shifts = (await admin.get("/api/v1/schedule/shift-templates")).json()["items"]
            morning_id, afternoon_id = shifts[0]["id"], shifts[1]["id"]

            room1_id = (
                await admin.post(
                    "/api/v1/schedule/rooms",
                    json={"name": "1 診", "sortOrder": 10},
                    headers=CSRF_HEADERS,
                )
            ).json()["id"]
            room2_id = (
                await admin.post(
                    "/api/v1/schedule/rooms",
                    json={"name": "2 診", "sortOrder": 20},
                    headers=CSRF_HEADERS,
                )
            ).json()["id"]

            # 建立週一早診 1 診 A 醫師、週二午診 2 診 B 醫師
            tpl1_resp = await admin.post(
                "/api/v1/schedule/weekly-templates",
                json={
                    "dayOfWeek": 1,
                    "shiftTemplateId": morning_id,
                    "roomId": room1_id,
                    "practitionerId": str(dr_a_id),
                    "defaultMaxQuota": 30,
                },
                headers=CSRF_HEADERS,
            )
            assert tpl1_resp.status_code == 201
            tpl1_id = tpl1_resp.json()["item"]["id"]

            tpl2_resp = await admin.post(
                "/api/v1/schedule/weekly-templates",
                json={
                    "dayOfWeek": 2,
                    "shiftTemplateId": afternoon_id,
                    "roomId": room2_id,
                    "practitionerId": str(dr_b_id),
                    "defaultMaxQuota": 25,
                },
                headers=CSRF_HEADERS,
            )
            assert tpl2_resp.status_code == 201

            # 重複同 (週一, 早診, 1 診) 必回 409
            dup_tpl = await admin.post(
                "/api/v1/schedule/weekly-templates",
                json={
                    "dayOfWeek": 1,
                    "shiftTemplateId": morning_id,
                    "roomId": room1_id,
                    "practitionerId": str(dr_b_id),
                },
                headers=CSRF_HEADERS,
            )
            assert dup_tpl.status_code == 409
            assert dup_tpl.json()["code"] == "SCHEDULE_WEEKLY_TEMPLATE_DUPLICATE"

            # 超過 90 天套用必回 400 SCHEDULE_DATE_RANGE_INVALID
            next_monday = date.today() + timedelta(days=(8 - date.today().isoweekday()))
            next_sunday = next_monday + timedelta(days=6)
            too_long = await admin.post(
                "/api/v1/schedule/weekly-templates/apply",
                json={
                    "startDate": next_monday.isoformat(),
                    "endDate": (next_monday + timedelta(days=90)).isoformat(),
                },
                headers=CSRF_HEADERS,
            )
            assert too_long.status_code == 400
            assert too_long.json()["code"] == "SCHEDULE_DATE_RANGE_INVALID"

            # 第一次一鍵套用下週 -> 建立 2 筆診次
            apply1 = await admin.post(
                "/api/v1/schedule/weekly-templates/apply",
                json={
                    "startDate": next_monday.isoformat(),
                    "endDate": next_sunday.isoformat(),
                },
                headers=CSRF_HEADERS,
            )
            assert apply1.status_code == 200
            body1 = apply1.json()
            assert body1["createdCount"] == 2
            assert body1["skippedOverlapCount"] == 0
            assert body1["skippedInactiveCount"] == 0

            # 第二次相同區間重複套用 -> 完全冪等跳過 2 筆重疊、不產生重複垃圾資料
            apply2 = await admin.post(
                "/api/v1/schedule/weekly-templates/apply",
                json={
                    "startDate": next_monday.isoformat(),
                    "endDate": next_sunday.isoformat(),
                },
                headers=CSRF_HEADERS,
            )
            assert apply2.status_code == 200
            body2 = apply2.json()
            assert body2["createdCount"] == 0
            assert body2["skippedOverlapCount"] == 2

            # 停用 2 診後檢視週表 hasInactiveReference=True，套用下下週會自動優雅跳過 2 診規則
            assert (
                await admin.patch(
                    f"/api/v1/schedule/rooms/{room2_id}",
                    json={"isActive": False},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            listed_tpls = (await admin.get("/api/v1/schedule/weekly-templates")).json()["items"]
            room2_tpl = next(item for item in listed_tpls if item["roomId"] == room2_id)
            assert room2_tpl["hasInactiveReference"] is True

            week2_mon = next_monday + timedelta(days=7)
            week2_sun = week2_mon + timedelta(days=6)
            apply3 = await admin.post(
                "/api/v1/schedule/weekly-templates/apply",
                json={"startDate": week2_mon.isoformat(), "endDate": week2_sun.isoformat()},
                headers=CSRF_HEADERS,
            )
            assert apply3.status_code == 200
            assert apply3.json()["createdCount"] == 1
            assert apply3.json()["skippedInactiveCount"] == 1

            # 刪除週表規則回 204，既有已開診次仍完整保留
            del_resp = await admin.delete(
                f"/api/v1/schedule/weekly-templates/{tpl1_id}",
                headers=CSRF_HEADERS,
            )
            assert del_resp.status_code == 204
            sessions_after_del = (
                await admin.get(
                    "/api/v1/schedule/sessions",
                    params={
                        "startDate": next_monday.isoformat(),
                        "endDate": next_sunday.isoformat(),
                    },
                )
            ).json()["items"]
            assert len(sessions_after_del) == 2
        finally:
            await admin.aclose()
    finally:
        await harness.close()


# 測試原因／保護點（TC-033、TC-062、02_02/D-08）：驗證櫃檯人員、護理師、醫師、藥師與平台管理員呼叫所有排班管理寫入 API
# （診間／班別／優先序／週表／開診／編輯／代診／停診）一律被拒絕回 403 FORBIDDEN，且平台管理員連唯讀查詢亦一律回 403（零臨床權限）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §API #01～#18、§測試與驗收條件 TC-033
async def test_schedule_rbac_strict_isolation_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        dr_id = await harness.create_clinic_staff(
            email="doctor@clinic.tw",
            display_name="陳建宏",
            roles=[ClinicRole.DOCTOR],
            password="Password123!",
        )
        await harness.create_clinic_staff(
            email="admin@clinic.tw",
            display_name="林雅婷",
            roles=[ClinicRole.ADMIN],
            password="Password123!",
        )
        await harness.create_clinic_staff(
            email="reception@clinic.tw",
            display_name="吳佳穎",
            roles=[ClinicRole.RECEPTIONIST],
            password="Password123!",
        )
        await harness.create_clinic_staff(
            email="nurse@clinic.tw",
            display_name="李怡君",
            roles=[ClinicRole.NURSE],
            password="Password123!",
        )
        await harness.create_clinic_staff(
            email="pharmacist@clinic.tw",
            display_name="黃志豪",
            roles=[ClinicRole.PHARMACIST],
            password="Password123!",
        )

        admin = await _login_client(harness, "admin@clinic.tw", "Password123!")
        reception = await _login_client(harness, "reception@clinic.tw", "Password123!")
        nurse = await _login_client(harness, "nurse@clinic.tw", "Password123!")
        doctor = await _login_client(harness, "doctor@clinic.tw", "Password123!")
        pharmacist = await _login_client(harness, "pharmacist@clinic.tw", "Password123!")
        platform = await _login_client(
            harness,
            harness.platform_email,
            harness.platform_password,
            is_platform=True,
        )
        try:
            # 先由管理員備好一間診間、班別與診次供測越權編輯／代診／停診
            shifts = (await admin.get("/api/v1/schedule/shift-templates")).json()["items"]
            morning_id = shifts[0]["id"]
            room_id = (
                await admin.post(
                    "/api/v1/schedule/rooms",
                    json={"name": "1 診"},
                    headers=CSRF_HEADERS,
                )
            ).json()["id"]
            today = date.today().isoformat()
            session_id = (
                await admin.post(
                    "/api/v1/schedule/sessions",
                    json={
                        "sessionDate": today,
                        "roomId": room_id,
                        "practitionerId": str(dr_id),
                        "shiftTemplateId": morning_id,
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()["item"]["id"]

            # 4 種非排班診所角色 + 平台管理員呼叫寫入與週表查詢 API 一律回 403
            for client in (reception, nurse, doctor, pharmacist, platform):
                assert (await client.get("/api/v1/schedule/weekly-templates")).status_code == 403
                assert (
                    await client.post(
                        "/api/v1/schedule/rooms",
                        json={"name": "越權診間"},
                        headers=CSRF_HEADERS,
                    )
                ).status_code == 403
                assert (
                    await client.patch(
                        f"/api/v1/schedule/rooms/{room_id}",
                        json={"isActive": False},
                        headers=CSRF_HEADERS,
                    )
                ).status_code == 403
                assert (
                    await client.post(
                        "/api/v1/schedule/shift-templates",
                        json={"name": "越權班", "startTime": "12:00", "endTime": "13:00"},
                        headers=CSRF_HEADERS,
                    )
                ).status_code == 403
                assert (
                    await client.post(
                        "/api/v1/schedule/sessions",
                        json={
                            "sessionDate": today,
                            "roomId": room_id,
                            "practitionerId": str(dr_id),
                            "shiftTemplateId": morning_id,
                        },
                        headers=CSRF_HEADERS,
                    )
                ).status_code == 403
                assert (
                    await client.post(
                        f"/api/v1/schedule/sessions/{session_id}/substitute",
                        json={"practitionerId": str(dr_id)},
                        headers=CSRF_HEADERS,
                    )
                ).status_code == 403
                assert (
                    await client.post(
                        f"/api/v1/schedule/sessions/{session_id}/suspend",
                        json={"reason": "越權停診"},
                        headers=CSRF_HEADERS,
                    )
                ).status_code == 403

            # 診所端非管理角色可唯讀查診間／班別／診次（供掛號與候診使用），但平台管理員連唯讀一律 403
            for clinic_client in (reception, nurse, doctor, pharmacist):
                assert (await clinic_client.get("/api/v1/schedule/rooms")).status_code == 200
                assert (
                    await clinic_client.get("/api/v1/schedule/shift-templates")
                ).status_code == 200
                assert (
                    await clinic_client.get(
                        "/api/v1/schedule/sessions",
                        params={"startDate": today, "endDate": today},
                    )
                ).status_code == 200

            assert (await platform.get("/api/v1/schedule/rooms")).status_code == 403
            assert (await platform.get("/api/v1/schedule/shift-templates")).status_code == 403
            assert (
                await platform.get(
                    "/api/v1/schedule/sessions",
                    params={"startDate": today, "endDate": today},
                )
            ).status_code == 403
        finally:
            await admin.aclose()
            await reception.aclose()
            await nurse.aclose()
            await doctor.aclose()
            await pharmacist.aclose()
            await platform.aclose()
    finally:
        await harness.close()


# 測試原因／保護點（02_02/D-04、D-05）：驗證主診人員由 Hybrid RBAC 能力 ENCOUNTER_WRITE 驅動（絕不寫死僅限 DOCTOR，
# 負責人授權護理師 ENCOUNTER_WRITE 後即可 0 秒出現在主診選單並開診，收回 DENY 後立即失去資格）；並驗證同診間併發開診僅 1 筆成功、其餘回 409 SCHEDULE_ROOM_TIME_CONFLICT（在真實 PG16 驗證 EXCLUDE USING gist 兜底）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §目標與範圍 #4、§API #08、#15
async def test_practitioner_hybrid_rbac_and_concurrent_room_conflict_e2e() -> None:
    import asyncio

    harness = await create_auth_integration_harness()
    try:
        owner_id = await harness.create_clinic_staff(
            email="owner@clinic.tw",
            display_name="王院長",
            roles=[ClinicRole.CLINIC_OWNER, ClinicRole.DOCTOR],
            password="OwnerPassword123!",
        )
        np_nurse_id = await harness.create_clinic_staff(
            email="np.nurse@clinic.tw",
            display_name="林專師",
            roles=[ClinicRole.NURSE],
            password="NursePassword123!",
        )

        owner = await _login_client(harness, "owner@clinic.tw", "OwnerPassword123!")
        try:
            # 1. 初始僅有王院長具 ENCOUNTER_WRITE，林專師尚未授權不可出現在主診選單
            prac_before = await owner.get("/api/v1/schedule/practitioners")
            assert prac_before.status_code == 200
            assert {item["id"] for item in prac_before.json()["items"]} == {str(owner_id)}

            # 2. 負責人透過 Hybrid RBAC 授予林專師 ENCOUNTER_WRITE -> 0 秒即可被排入主診並記錄角色快照 NURSE
            grant_resp = await owner.patch(
                f"/api/v1/staff/{np_nurse_id}",
                json={
                    "displayName": "林專師",
                    "email": "np.nurse@clinic.tw",
                    "roles": ["NURSE"],
                    "permissionOverrides": [{"permission": "ENCOUNTER_WRITE", "effect": "GRANT"}],
                },
                headers=CSRF_HEADERS,
            )
            assert grant_resp.status_code == 200

            prac_after = await owner.get("/api/v1/schedule/practitioners")
            assert {item["id"] for item in prac_after.json()["items"]} == {
                str(owner_id),
                str(np_nurse_id),
            }

            shifts = (await owner.get("/api/v1/schedule/shift-templates")).json()["items"]
            room_id = (
                await owner.post(
                    "/api/v1/schedule/rooms",
                    json={"name": "衛教門診間"},
                    headers=CSRF_HEADERS,
                )
            ).json()["id"]
            target_date = (date.today() + timedelta(days=3)).isoformat()

            np_session = await owner.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": target_date,
                    "roomId": room_id,
                    "practitionerId": str(np_nurse_id),
                    "shiftTemplateId": shifts[0]["id"],
                },
                headers=CSRF_HEADERS,
            )
            assert np_session.status_code == 201
            assert np_session.json()["item"]["practitionerNameSnapshot"] == "林專師"
            assert np_session.json()["item"]["practitionerRoleSnapshot"] == "NURSE"

            # 2b. 收回 ENCOUNTER_WRITE（DENY）後 0 秒從主診選單消失，且不可再指派開診（400）
            deny_resp = await owner.patch(
                f"/api/v1/staff/{np_nurse_id}",
                json={
                    "displayName": "林專師",
                    "email": "np.nurse@clinic.tw",
                    "roles": ["NURSE"],
                    "permissionOverrides": [{"permission": "ENCOUNTER_WRITE", "effect": "DENY"}],
                },
                headers=CSRF_HEADERS,
            )
            assert deny_resp.status_code == 200
            prac_revoked = await owner.get("/api/v1/schedule/practitioners")
            assert {item["id"] for item in prac_revoked.json()["items"]} == {str(owner_id)}

            revoked_session = await owner.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": (date.today() + timedelta(days=5)).isoformat(),
                    "roomId": room_id,
                    "practitionerId": str(np_nurse_id),
                    "shiftTemplateId": shifts[0]["id"],
                },
                headers=CSRF_HEADERS,
            )
            assert revoked_session.status_code == 400
            assert revoked_session.json()["code"] == "SCHEDULE_PRACTITIONER_NOT_ELIGIBLE"

            # 3. 併發雙請求搶開同日同診間同時段：必然恰好 1 筆 201、另 1 筆 409 SCHEDULE_ROOM_TIME_CONFLICT
            concurrent_date = (date.today() + timedelta(days=4)).isoformat()
            payload = {
                "sessionDate": concurrent_date,
                "roomId": room_id,
                "practitionerId": str(owner_id),
                "shiftTemplateId": shifts[0]["id"],
            }
            r1, r2 = await asyncio.gather(
                owner.post("/api/v1/schedule/sessions", json=payload, headers=CSRF_HEADERS),
                owner.post("/api/v1/schedule/sessions", json=payload, headers=CSRF_HEADERS),
            )
            statuses = sorted([r1.status_code, r2.status_code])
            assert statuses == [201, 409], (r1.status_code, r1.text, r2.status_code, r2.text)
            conflict_resp = r1 if r1.status_code == 409 else r2
            assert conflict_resp.json()["code"] == "SCHEDULE_ROOM_TIME_CONFLICT"
        finally:
            await owner.aclose()
    finally:
        await harness.close()
