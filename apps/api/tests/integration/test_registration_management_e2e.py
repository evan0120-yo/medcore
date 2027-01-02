import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import UUID

import httpx

from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.modules.registration.enums.registration_enums import RegistrationStatus
from medhub_api.modules.registration.services.commands.registration_command_service import (
    today_taipei,
)
from tests.integration.auth_test_harness import (
    CSRF_HEADERS,
    AuthIntegrationHarness,
    create_auth_integration_harness,
)


@asynccontextmanager
async def _login_clinic(
    harness: AuthIntegrationHarness,
    *,
    email: str,
    password: str,
) -> AsyncGenerator[httpx.AsyncClient, None]:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=harness.app),
        base_url="http://testserver",
    ) as client:
        resp = await client.post(
            "/api/v1/auth/login/password",
            json={"email": email, "password": password},
            headers=CSRF_HEADERS,
        )
        assert resp.status_code == 200, resp.text
        yield client


async def _bootstrap_registration_fixture(
    harness: AuthIntegrationHarness,
) -> dict[str, object]:
    """建立 02_03 整合測試共用人員、病人與診間基礎資料。"""
    owner_id = await harness.create_clinic_staff(
        email="owner@medhub.local",
        display_name="王明德",
        roles=[ClinicRole.CLINIC_OWNER, ClinicRole.DOCTOR],
        password="OwnerPassword123!",
    )
    dr_b_id = await harness.create_clinic_staff(
        email="dr.chen@medhub.local",
        display_name="陳建宏",
        roles=[ClinicRole.DOCTOR],
        password="DoctorPassword123!",
    )
    admin_id = await harness.create_clinic_staff(
        email="admin@medhub.local",
        display_name="李行政",
        roles=[ClinicRole.ADMIN],
        password="AdminPassword123!",
    )
    reception_id = await harness.create_clinic_staff(
        email="reception@medhub.local",
        display_name="林櫃檯",
        roles=[ClinicRole.RECEPTIONIST],
        password="ReceptionPassword123!",
    )
    nurse_id = await harness.create_clinic_staff(
        email="nurse@medhub.local",
        display_name="張護理",
        roles=[ClinicRole.NURSE],
        password="NursePassword123!",
    )
    pharmacist_id = await harness.create_clinic_staff(
        email="pharmacist@medhub.local",
        display_name="吳藥師",
        roles=[ClinicRole.PHARMACIST],
        password="PharmacistPassword123!",
    )

    async with _login_clinic(
        harness, email="admin@medhub.local", password="AdminPassword123!"
    ) as admin:
        r1 = await admin.post(
            "/api/v1/schedule/rooms",
            json={"name": "1 診", "roomCode": "R01", "sortOrder": 10},
            headers=CSRF_HEADERS,
        )
        assert r1.status_code == 201, r1.text
        room1_id = r1.json()["id"]

        r2 = await admin.post(
            "/api/v1/schedule/rooms",
            json={"name": "2 診", "roomCode": "R02", "sortOrder": 20},
            headers=CSRF_HEADERS,
        )
        assert r2.status_code == 201, r2.text
        room2_id = r2.json()["id"]

        shifts_resp = await admin.get("/api/v1/schedule/shift-templates")
        assert shifts_resp.status_code == 200
        shifts = {item["name"]: item["id"] for item in shifts_resp.json()["items"]}

    async with _login_clinic(
        harness, email="reception@medhub.local", password="ReceptionPassword123!"
    ) as reception:
        p1 = await reception.post(
            "/api/v1/patients",
            json={
                "name": "王小明",
                "gender": "MALE",
                "birthDate": "1990-05-15",
                "phone": "0912-345-678",
                "address": "台北市大安區仁愛路四段 100 號",
                "idType": "NATIONAL_ID",
                "idNumber": "A123456789",
            },
            headers=CSRF_HEADERS,
        )
        assert p1.status_code == 201, p1.text

        p2 = await reception.post(
            "/api/v1/patients",
            json={
                "name": "陳小美",
                "gender": "FEMALE",
                "birthDate": "1992-08-20",
                "phone": "0922-111-222",
                "address": "台北市信義區松高路 10 號",
                "idType": "NATIONAL_ID",
                "idNumber": "B223456782",
            },
            headers=CSRF_HEADERS,
        )
        assert p2.status_code == 201, p2.text

        p3 = await reception.post(
            "/api/v1/patients",
            json={
                "name": "林志明",
                "gender": "MALE",
                "birthDate": "1985-01-10",
                "phone": "0933-444-555",
                "address": "新北市板橋區文化路一段 50 號",
                "idType": "NONE",
            },
            headers=CSRF_HEADERS,
        )
        assert p3.status_code == 201, p3.text

    # 為王小明加上 Penicillin 過敏史，驗證掛號列表與稽核絕不洩露過敏明文
    async with _login_clinic(
        harness, email="owner@medhub.local", password="OwnerPassword123!"
    ) as owner:
        allergy_resp = await owner.put(
            f"/api/v1/patients/{p1.json()['id']}/allergies",
            json={
                "allergyStatus": "HAS_ALLERGY",
                "majorClinicalNotes": "高風險藥物過敏",
                "items": [
                    {
                        "substance": "Penicillin",
                        "category": "MEDICATION",
                        "reaction": "皮疹",
                        "severity": "SEVERE",
                    }
                ],
                "removals": [],
            },
            headers=CSRF_HEADERS,
        )
        assert allergy_resp.status_code == 200, allergy_resp.text

    return {
        "owner_id": owner_id,
        "dr_b_id": dr_b_id,
        "admin_id": admin_id,
        "reception_id": reception_id,
        "nurse_id": nurse_id,
        "pharmacist_id": pharmacist_id,
        "room1_id": room1_id,
        "room2_id": room2_id,
        "morning_id": shifts["早診"],
        "afternoon_id": shifts["午診"],
        "evening_id": shifts["晚診"],
        "p1_id": p1.json()["id"],
        "p2_id": p2.json()["id"],
        "p3_id": p3.json()["id"],
    }


# 測試原因／保護點（TC-035、TC-036、TC-037、TC-038、TC-042、TC-044、02_03/D-02、D-05、D-08、D-11）：
# 端對端驗證雙軌建立掛號、現場禁約時與半開時段檢核、過去日期禁掛與今日超時放行、防重掛與退掛後重掛、
# 額滿 409 與加號二次確認（未滿額誤傳 allowOverbook=true 仍記 isOverbooked=false）、初複診動態判定、
# 號序嚴格單調永不回填，以及掛號清單與詳情防窺零過敏明文。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-04、T-05、T-09
async def test_dual_track_registration_quota_overbook_visit_type_and_sequence_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        fx = await _bootstrap_registration_fixture(harness)
        today = today_taipei()
        yesterday = today - timedelta(days=1)

        async with (
            _login_clinic(
                harness, email="admin@medhub.local", password="AdminPassword123!"
            ) as admin,
            _login_clinic(
                harness, email="reception@medhub.local", password="ReceptionPassword123!"
            ) as reception,
        ):
            # 建立昨日診次、今日 1 診早診（限額 2）、今日 2 診午診（不限額）
            s_yest = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": yesterday.isoformat(),
                    "roomId": fx["room1_id"],
                    "practitionerId": str(fx["owner_id"]),
                    "shiftTemplateId": fx["morning_id"],
                },
                headers=CSRF_HEADERS,
            )
            assert s_yest.status_code == 201
            yest_session_id = s_yest.json()["item"]["id"]

            s_today = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": today.isoformat(),
                    "roomId": fx["room1_id"],
                    "practitionerId": str(fx["owner_id"]),
                    "shiftTemplateId": fx["morning_id"],
                    "maxQuota": 2,
                },
                headers=CSRF_HEADERS,
            )
            assert s_today.status_code == 201
            today_session_id = s_today.json()["item"]["id"]

            # 1. D-11：過去日期禁止新建掛號 -> 409 REGISTRATION_PAST_SESSION_NOT_ALLOWED
            past_resp = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": yest_session_id,
                    "patientId": fx["p1_id"],
                    "registrationType": "APPOINTMENT",
                },
                headers=CSRF_HEADERS,
            )
            assert past_resp.status_code == 409
            assert past_resp.json()["code"] == "REGISTRATION_PAST_SESSION_NOT_ALLOWED"

            # 2. TC-044：WALK_IN 帶 appointmentTime -> 400；APPOINTMENT 時間超界（12:00 半開排除）-> 400
            walk_in_with_time = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": today_session_id,
                    "patientId": fx["p1_id"],
                    "registrationType": "WALK_IN",
                    "appointmentTime": "09:30",
                },
                headers=CSRF_HEADERS,
            )
            assert walk_in_with_time.status_code == 400
            assert walk_in_with_time.json()["code"] == "REGISTRATION_APPOINTMENT_TIME_NOT_ALLOWED"

            out_of_range = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": today_session_id,
                    "patientId": fx["p1_id"],
                    "registrationType": "APPOINTMENT",
                    "appointmentTime": "12:00",
                },
                headers=CSRF_HEADERS,
            )
            assert out_of_range.status_code == 400
            assert out_of_range.json()["code"] == "REGISTRATION_APPOINTMENT_TIME_OUT_OF_RANGE"

            # 3. TC-035 & TC-038 & D-08：預約掛號（帶 09:30 且未滿額故意傳 allowOverbook=true）
            # -> #1 BOOKED、初診 FIRST_VISIT、isOverbooked 必為 False（依實際是否滿額計算）
            reg1_resp = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": today_session_id,
                    "patientId": fx["p1_id"],
                    "registrationType": "APPOINTMENT",
                    "appointmentTime": "09:30",
                    "allowOverbook": True,
                    "notes": "電話預約",
                },
                headers=CSRF_HEADERS,
            )
            assert reg1_resp.status_code == 201, reg1_resp.text
            reg1 = reg1_resp.json()
            assert reg1["sequenceNo"] == 1
            assert reg1["queueRank"] == 1000
            assert reg1["status"] == "BOOKED"
            assert reg1["registrationType"] == "APPOINTMENT"
            assert reg1["appointmentTime"] == "09:30"
            assert reg1["visitType"] == "FIRST_VISIT"
            assert reg1["isOverbooked"] is False
            assert reg1["hasClinicalAlert"] is True
            assert reg1["patientAllergyStatus"] == "HAS_ALLERGY"
            # 防窺驗證：回傳 JSON 不得包含任何過敏藥物明文
            assert "Penicillin" not in reg1_resp.text

            # 4. TC-036：同一診次重複掛號同一病患 -> 409 REGISTRATION_DUPLICATE_IN_SESSION
            dup_resp = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": today_session_id,
                    "patientId": fx["p1_id"],
                    "registrationType": "WALK_IN",
                },
                headers=CSRF_HEADERS,
            )
            assert dup_resp.status_code == 409
            assert dup_resp.json()["code"] == "REGISTRATION_DUPLICATE_IN_SESSION"

            # 5. TC-035：現場掛號病患 2 -> #2 CHECKED_IN、checkedInAt 非空，此時診次達上限 2/2
            reg2_resp = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": today_session_id,
                    "patientId": fx["p2_id"],
                    "registrationType": "WALK_IN",
                },
                headers=CSRF_HEADERS,
            )
            assert reg2_resp.status_code == 201
            reg2 = reg2_resp.json()
            assert reg2["sequenceNo"] == 2
            assert reg2["status"] == "CHECKED_IN"
            assert reg2["checkedInAt"] is not None
            assert reg2["appointmentTime"] is None

            # 驗證診次摘要即時回報滿額（activeCount=2, remainingQuota=0, isFull=True）
            sessions_summary = await reception.get(
                "/api/v1/registrations/sessions",
                params={"startDate": today.isoformat(), "endDate": today.isoformat()},
            )
            assert sessions_summary.status_code == 200
            summary_item = next(
                s for s in sessions_summary.json()["items"] if s["id"] == today_session_id
            )
            assert summary_item["activeCount"] == 2
            assert summary_item["remainingQuota"] == 0
            assert summary_item["isFull"] is True

            # 6. TC-037：第 3 人不帶加號確認 -> 409 REGISTRATION_SESSION_FULL；帶 allowOverbook=true -> #3 且 isOverbooked=True
            full_resp = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": today_session_id,
                    "patientId": fx["p3_id"],
                    "registrationType": "APPOINTMENT",
                },
                headers=CSRF_HEADERS,
            )
            assert full_resp.status_code == 409
            assert full_resp.json()["code"] == "REGISTRATION_SESSION_FULL"
            assert full_resp.json()["details"] == {"activeCount": 2, "maxQuota": 2}

            overbook_resp = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": today_session_id,
                    "patientId": fx["p3_id"],
                    "registrationType": "APPOINTMENT",
                    "allowOverbook": True,
                },
                headers=CSRF_HEADERS,
            )
            assert overbook_resp.status_code == 201
            reg3 = overbook_resp.json()
            assert reg3["sequenceNo"] == 3
            assert reg3["isOverbooked"] is True

            # 7. TC-042 & TC-036 退掛後重掛：將 #1 退掛 -> 變 CANCELLED；原病患重掛同一診次取得 #4（號序永不回填 #1）
            cancel_resp = await reception.post(
                f"/api/v1/registrations/{reg1['id']}/cancel",
                json={"reason": "病患改期先退掛"},
                headers=CSRF_HEADERS,
            )
            assert cancel_resp.status_code == 200
            assert cancel_resp.json()["status"] == "CANCELLED"
            assert cancel_resp.json()["cancelReason"] == "病患改期先退掛"

            # 終態不可重複退掛 -> 409 REGISTRATION_TERMINAL_STATE
            cancel_again = await reception.post(
                f"/api/v1/registrations/{reg1['id']}/cancel",
                json={"reason": "重複退掛"},
                headers=CSRF_HEADERS,
            )
            assert cancel_again.status_code == 409
            assert cancel_again.json()["code"] == "REGISTRATION_TERMINAL_STATE"

            # 模擬病患 1 完成過一次舊診（改為 COMPLETED）後再重掛 -> 應自動識別為 RETURN_VISIT（TC-038）
            await harness.set_registration_status(
                UUID(reg1["id"]),
                RegistrationStatus.COMPLETED,
                actual_practitioner_id=fx["owner_id"],  # type: ignore[arg-type]
                actual_practitioner_name="王明德",
                actual_practitioner_role="DOCTOR",
            )
            # 先把 reg2 退掛以空出空間避免重複衝突（p1 在 today_session 已有 COMPLETED，依 ACTIVE_STATUSES 仍算 active）
            # 改開第二個診次驗證 p1 複診識別（TC-038）與原診次退掛後重掛新號序（TC-042）
            cancel_reg2 = await reception.post(
                f"/api/v1/registrations/{reg2['id']}/cancel",
                json={"reason": "退掛驗證重掛號序"},
                headers=CSRF_HEADERS,
            )
            assert cancel_reg2.status_code == 200

            rereg_p2 = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": today_session_id,
                    "patientId": fx["p2_id"],
                    "registrationType": "WALK_IN",
                    "allowOverbook": True,
                },
                headers=CSRF_HEADERS,
            )
            assert rereg_p2.status_code == 201
            assert rereg_p2.json()["sequenceNo"] == 4
            assert rereg_p2.json()["visitType"] == "FIRST_VISIT"

            # 開今日 2 診午診讓已有 COMPLETED 紀錄之 p1 掛號 -> 應判為 RETURN_VISIT（TC-038）
            s_aft = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": today.isoformat(),
                    "roomId": fx["room2_id"],
                    "practitionerId": str(fx["dr_b_id"]),
                    "shiftTemplateId": fx["afternoon_id"],
                },
                headers=CSRF_HEADERS,
            )
            assert s_aft.status_code == 201
            p1_return_resp = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": s_aft.json()["item"]["id"],
                    "patientId": fx["p1_id"],
                    "registrationType": "APPOINTMENT",
                },
                headers=CSRF_HEADERS,
            )
            assert p1_return_resp.status_code == 201
            assert p1_return_resp.json()["visitType"] == "RETURN_VISIT"
    finally:
        await harness.close()


# 測試原因／保護點（TC-030、TC-031、TC-040、02_03/D-01、D-03、D-04）：
# 端對端驗證跨 Boundary Port 連動：整診代診僅動態更新未進診間掛號而鎖定既有看診中／完診主診；
# 停診遇看診中病患先回 409、二次確認後轉 SUSPENDING 續保診間排他鎖且同交易將未進診間轉待改約；
# 最後一位看診中離診後自動收口轉 SUSPENDED 釋放診間排他鎖可重開補診；停診待改約清單可一鍵改約並留存原停診軌跡。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-02、T-05、T-09
async def test_schedule_substitute_and_graceful_suspend_drain_lifecycle_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        fx = await _bootstrap_registration_fixture(harness)
        tomorrow = today_taipei() + timedelta(days=1)

        async with (
            _login_clinic(
                harness, email="admin@medhub.local", password="AdminPassword123!"
            ) as admin,
            _login_clinic(
                harness, email="reception@medhub.local", password="ReceptionPassword123!"
            ) as reception,
        ):
            # 開設明日 1 診早診（王明德）與 2 診午診（陳建宏，作為改約目標）
            s1 = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": tomorrow.isoformat(),
                    "roomId": fx["room1_id"],
                    "practitionerId": str(fx["owner_id"]),
                    "shiftTemplateId": fx["morning_id"],
                },
                headers=CSRF_HEADERS,
            )
            assert s1.status_code == 201
            s1_id = s1.json()["item"]["id"]

            s2 = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": tomorrow.isoformat(),
                    "roomId": fx["room2_id"],
                    "practitionerId": str(fx["dr_b_id"]),
                    "shiftTemplateId": fx["afternoon_id"],
                },
                headers=CSRF_HEADERS,
            )
            assert s2.status_code == 201
            s2_id = s2.json()["item"]["id"]

            # 3 位病患掛入 1 診早診：p1 模擬 COMPLETED（鎖定王明德）、p2 模擬 IN_CONSULTATION（鎖定王明德）、p3 維持 BOOKED（未進診間）
            r1 = (
                await reception.post(
                    "/api/v1/registrations",
                    json={
                        "sessionId": s1_id,
                        "patientId": fx["p1_id"],
                        "registrationType": "APPOINTMENT",
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()
            r2 = (
                await reception.post(
                    "/api/v1/registrations",
                    json={
                        "sessionId": s1_id,
                        "patientId": fx["p2_id"],
                        "registrationType": "WALK_IN",
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()
            r3 = (
                await reception.post(
                    "/api/v1/registrations",
                    json={
                        "sessionId": s1_id,
                        "patientId": fx["p3_id"],
                        "registrationType": "APPOINTMENT",
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()

            await harness.set_registration_status(
                UUID(r1["id"]),
                RegistrationStatus.COMPLETED,
                actual_practitioner_id=fx["owner_id"],  # type: ignore[arg-type]
                actual_practitioner_name="王明德",
                actual_practitioner_role="DOCTOR",
            )
            await harness.set_registration_status(
                UUID(r2["id"]),
                RegistrationStatus.IN_CONSULTATION,
                actual_practitioner_id=fx["owner_id"],  # type: ignore[arg-type]
                actual_practitioner_name="王明德",
                actual_practitioner_role="DOCTOR",
            )

            # 1. TC-030：整診代診（王明德 -> 陳建宏）
            sub_resp = await admin.post(
                f"/api/v1/schedule/sessions/{s1_id}/substitute",
                json={"practitionerId": str(fx["dr_b_id"]), "reason": "院長急會由陳醫師代診"},
                headers=CSRF_HEADERS,
            )
            assert sub_resp.status_code == 200, sub_resp.text
            assert sub_resp.json()["linkedUnconsultedCount"] == 1

            # 驗證列表：r1(COMPLETED) & r2(IN_CONSULTATION) 仍鎖定王明德；r3(BOOKED) 已動態改顯示陳建宏
            roster = (
                await reception.get("/api/v1/registrations", params={"sessionId": s1_id})
            ).json()["items"]
            by_id = {item["id"]: item for item in roster}
            assert by_id[r1["id"]]["effectivePractitionerName"] == "王明德"
            assert by_id[r1["id"]]["practitionerLocked"] is True
            assert by_id[r2["id"]]["effectivePractitionerName"] == "王明德"
            assert by_id[r2["id"]]["practitionerLocked"] is True
            assert by_id[r3["id"]]["effectivePractitionerName"] == "陳建宏"
            assert by_id[r3["id"]]["practitionerLocked"] is False

            # 2. D-03 & TC-031：停診遇看診中病患（r2）
            # 第一次未帶確認 -> 409 SCHEDULE_SESSION_HAS_ACTIVE_CONSULTATION
            first_suspend = await admin.post(
                f"/api/v1/schedule/sessions/{s1_id}/suspend",
                json={"reason": "醫師身體不適臨時停診"},
                headers=CSRF_HEADERS,
            )
            assert first_suspend.status_code == 409
            assert first_suspend.json()["code"] == "SCHEDULE_SESSION_HAS_ACTIVE_CONSULTATION"
            assert first_suspend.json()["details"] == {
                "inConsultationCount": 1,
                "pendingRegistrationCount": 1,
                "completedCount": 1,
            }

            # 第二次帶 confirmWithActiveConsultation=True -> 轉 SUSPENDING，r3 轉待改約，r1/r2 原封不動
            confirm_suspend = await admin.post(
                f"/api/v1/schedule/sessions/{s1_id}/suspend",
                json={"reason": "醫師身體不適臨時停診", "confirmWithActiveConsultation": True},
                headers=CSRF_HEADERS,
            )
            assert confirm_suspend.status_code == 200, confirm_suspend.text
            assert confirm_suspend.json()["item"]["status"] == "SUSPENDING"
            assert confirm_suspend.json()["affectedRegistrationCount"] == 1
            assert confirm_suspend.json()["inConsultationCount"] == 1

            # SUSPENDING 期間：禁止新掛號（409 REGISTRATION_SESSION_NOT_OPEN）、禁止編輯／重停（409 SCHEDULE_SESSION_SUSPENDING）、
            # 且實體診間排他鎖持續有效（同日同時段 1 診不可搶開 -> 409 SCHEDULE_ROOM_TIME_CONFLICT）
            new_reg_blocked = await reception.post(
                "/api/v1/registrations",
                json={
                    "sessionId": s1_id,
                    "patientId": fx["p1_id"],
                    "registrationType": "APPOINTMENT",
                },
                headers=CSRF_HEADERS,
            )
            assert new_reg_blocked.status_code == 409
            assert new_reg_blocked.json()["code"] == "REGISTRATION_SESSION_NOT_OPEN"

            edit_blocked = await admin.patch(
                f"/api/v1/schedule/sessions/{s1_id}",
                json={"maxQuota": 10},
                headers=CSRF_HEADERS,
            )
            assert edit_blocked.status_code == 409
            assert edit_blocked.json()["code"] == "SCHEDULE_SESSION_SUSPENDING"

            reopen_during_drain = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": tomorrow.isoformat(),
                    "roomId": fx["room1_id"],
                    "practitionerId": str(fx["owner_id"]),
                    "shiftTemplateId": fx["morning_id"],
                },
                headers=CSRF_HEADERS,
            )
            assert reopen_during_drain.status_code == 409
            assert reopen_during_drain.json()["code"] == "SCHEDULE_ROOM_TIME_CONFLICT"

            # 3. 模擬最後一位看診中病患（r2）完診並觸發自動收口鉤子 -> SUSPENDING 轉 SUSPENDED 且釋放 1 診排他鎖
            await harness.set_registration_status(UUID(r2["id"]), RegistrationStatus.COMPLETED)
            finalized = await harness.trigger_finalize_suspending_if_drained(
                UUID(s1_id),
                actor_user_id=fx["dr_b_id"],  # type: ignore[arg-type]
                actor_name_snapshot="陳建宏",
            )
            assert finalized is True

            # 二次呼叫收口具冪等性，回傳 False
            finalized_again = await harness.trigger_finalize_suspending_if_drained(
                UUID(s1_id),
                actor_user_id=fx["dr_b_id"],  # type: ignore[arg-type]
                actor_name_snapshot="陳建宏",
            )
            assert finalized_again is False

            # 收口後 1 診早診排他鎖自動釋放，可順利補開新診
            reopen_after_drain = await admin.post(
                "/api/v1/schedule/sessions",
                json={
                    "sessionDate": tomorrow.isoformat(),
                    "roomId": fx["room1_id"],
                    "practitionerId": str(fx["owner_id"]),
                    "shiftTemplateId": fx["morning_id"],
                },
                headers=CSRF_HEADERS,
            )
            assert reopen_after_drain.status_code == 201

            # 4. TC-040：停診待改約聯絡清單僅出現 r3（含電話與停診原因），改約至 s2 後變 BOOKED 並留下改掛軌跡
            pending_resp = await reception.get(
                "/api/v1/registrations",
                params={"status": "SUSPENDED_PENDING_RESCHEDULE", "sessionId": s1_id},
            )
            assert pending_resp.status_code == 200
            pending_items = pending_resp.json()["items"]
            assert [item["id"] for item in pending_items] == [r3["id"]]
            assert pending_items[0]["patientPhone"] == "0933-444-555"
            assert pending_items[0]["sessionSuspendReason"] == "醫師身體不適臨時停診"

            reschedule_resp = await reception.post(
                f"/api/v1/registrations/{r3['id']}/reschedule",
                json={"targetSessionId": s2_id, "reason": "電話協調改約 2 診午診"},
                headers=CSRF_HEADERS,
            )
            assert reschedule_resp.status_code == 200, reschedule_resp.text
            detail = reschedule_resp.json()
            assert detail["item"]["sessionId"] == s2_id
            assert detail["item"]["status"] == "BOOKED"
            assert detail["item"]["sequenceNo"] == 1
            assert len(detail["rescheduleLogs"]) == 1
            assert detail["rescheduleLogs"][0]["fromSessionId"] == s1_id
            assert detail["rescheduleLogs"][0]["fromStatus"] == "SUSPENDED_PENDING_RESCHEDULE"
            assert detail["rescheduleLogs"][0]["toSessionId"] == s2_id
            assert detail["rescheduleLogs"][0]["toSequenceNo"] == 1
    finally:
        await harness.close()


# 測試原因／保護點（TC-039、TC-041、TC-042、02_03/D-06、D-07、D-09）：
# 端對端驗證併發原子跨診次改掛：
# 1) 目標診次滿額失敗時全交易回滾，原診次掛號狀態與號序 100% 完好；
# 2) WALK_IN 同日改掛維持 CHECKED_IN、跨日改掛自動轉 APPOINTMENT/BOOKED 並清空舊約時；
# 3) 併發雙向交叉改掛（A→B 與 B→A 同時執行）靠 UUID 升冪雙鎖零死鎖全數成功；
# 4) 改掛至同診次 400、IN_CONSULTATION 鎖定禁改掛／退掛 409。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-05、T-09
async def test_atomic_reschedule_rollback_and_concurrent_cross_swap_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        fx = await _bootstrap_registration_fixture(harness)
        today = today_taipei()
        tomorrow = today + timedelta(days=1)

        async with (
            _login_clinic(
                harness, email="admin@medhub.local", password="AdminPassword123!"
            ) as admin,
            _login_clinic(
                harness, email="reception@medhub.local", password="ReceptionPassword123!"
            ) as reception,
        ):
            # 今日 A 診（1 診早診，限額 2）、今日 B 診（2 診午診，限額 1）、明日 C 診（1 診早診，限額 5）
            sa = (
                await admin.post(
                    "/api/v1/schedule/sessions",
                    json={
                        "sessionDate": today.isoformat(),
                        "roomId": fx["room1_id"],
                        "practitionerId": str(fx["owner_id"]),
                        "shiftTemplateId": fx["morning_id"],
                        "maxQuota": 2,
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()["item"]["id"]

            sb = (
                await admin.post(
                    "/api/v1/schedule/sessions",
                    json={
                        "sessionDate": today.isoformat(),
                        "roomId": fx["room2_id"],
                        "practitionerId": str(fx["dr_b_id"]),
                        "shiftTemplateId": fx["afternoon_id"],
                        "maxQuota": 1,
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()["item"]["id"]

            sc = (
                await admin.post(
                    "/api/v1/schedule/sessions",
                    json={
                        "sessionDate": tomorrow.isoformat(),
                        "roomId": fx["room1_id"],
                        "practitionerId": str(fx["owner_id"]),
                        "shiftTemplateId": fx["morning_id"],
                        "maxQuota": 5,
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()["item"]["id"]

            # p1 現場掛入 A(#1)，p2 預約掛入 B(#1，使 B 滿額 1/1)
            reg_p1 = (
                await reception.post(
                    "/api/v1/registrations",
                    json={
                        "sessionId": sa,
                        "patientId": fx["p1_id"],
                        "registrationType": "WALK_IN",
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()
            reg_p2 = (
                await reception.post(
                    "/api/v1/registrations",
                    json={
                        "sessionId": sb,
                        "patientId": fx["p2_id"],
                        "registrationType": "APPOINTMENT",
                        "appointmentTime": "14:30",
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()

            # 1. 改掛至同診次 -> 400 REGISTRATION_SAME_SESSION_RESCHEDULE
            same_resp = await reception.post(
                f"/api/v1/registrations/{reg_p1['id']}/reschedule",
                json={"targetSessionId": sa},
                headers=CSRF_HEADERS,
            )
            assert same_resp.status_code == 400
            assert same_resp.json()["code"] == "REGISTRATION_SAME_SESSION_RESCHEDULE"

            # 2. TC-041：p1 改掛至已滿額之 B 診（未勾加號）-> 409 REGISTRATION_SESSION_FULL，且原單 100% 維持在 A 診 #1 CHECKED_IN
            full_fail = await reception.post(
                f"/api/v1/registrations/{reg_p1['id']}/reschedule",
                json={"targetSessionId": sb, "allowOverbook": False},
                headers=CSRF_HEADERS,
            )
            assert full_fail.status_code == 409
            assert full_fail.json()["code"] == "REGISTRATION_SESSION_FULL"

            check_p1 = (await reception.get(f"/api/v1/registrations/{reg_p1['id']}")).json()
            assert check_p1["item"]["sessionId"] == sa
            assert check_p1["item"]["sequenceNo"] == 1
            assert check_p1["item"]["status"] == "CHECKED_IN"
            assert check_p1["rescheduleLogs"] == []

            # 3. D-07：將 B 診名額放寬為 3 後，同時併發執行雙向交叉改掛（p1: A→B & p2: B→A），驗證 UUID 升冪鎖零死鎖雙雙成功
            assert (
                await admin.patch(
                    f"/api/v1/schedule/sessions/{sb}",
                    json={"maxQuota": 3},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200

            async with (
                _login_clinic(
                    harness, email="reception@medhub.local", password="ReceptionPassword123!"
                ) as c1,
                _login_clinic(
                    harness, email="reception@medhub.local", password="ReceptionPassword123!"
                ) as c2,
            ):
                resp_a_to_b, resp_b_to_a = await asyncio.gather(
                    c1.post(
                        f"/api/v1/registrations/{reg_p1['id']}/reschedule",
                        json={"targetSessionId": sb, "reason": "同日改掛至 2 診午診"},
                        headers=CSRF_HEADERS,
                    ),
                    c2.post(
                        f"/api/v1/registrations/{reg_p2['id']}/reschedule",
                        json={"targetSessionId": sa, "reason": "同日改掛至 1 診早診"},
                        headers=CSRF_HEADERS,
                    ),
                )
            assert resp_a_to_b.status_code == 200, resp_a_to_b.text
            assert resp_b_to_a.status_code == 200, resp_b_to_a.text

            # 驗證 WALK_IN 同日改掛維持 CHECKED_IN 與 WALK_IN；APPOINTMENT 留空清空舊 14:30 約時
            d1 = resp_a_to_b.json()
            assert d1["item"]["sessionId"] == sb
            assert d1["item"]["sequenceNo"] == 2
            assert d1["item"]["registrationType"] == "WALK_IN"
            assert d1["item"]["status"] == "CHECKED_IN"

            d2 = resp_b_to_a.json()
            assert d2["item"]["sessionId"] == sa
            assert d2["item"]["sequenceNo"] == 2
            assert d2["item"]["appointmentTime"] is None

            # 4. TC-039 & D-06：將 WALK_IN (p1) 跨日改掛至明日 C 診 -> 自動轉 APPOINTMENT + BOOKED，並累計 2 筆改掛軌跡
            cross_day = await reception.post(
                f"/api/v1/registrations/{reg_p1['id']}/reschedule",
                json={
                    "targetSessionId": sc,
                    "appointmentTime": "10:00",
                    "reason": "改約明日早診",
                },
                headers=CSRF_HEADERS,
            )
            assert cross_day.status_code == 200, cross_day.text
            d1_cross = cross_day.json()
            assert d1_cross["item"]["sessionId"] == sc
            assert d1_cross["item"]["registrationType"] == "APPOINTMENT"
            assert d1_cross["item"]["status"] == "BOOKED"
            assert d1_cross["item"]["appointmentTime"] == "10:00"
            assert d1_cross["item"]["checkedInAt"] is None
            assert len(d1_cross["rescheduleLogs"]) == 2

            # 5. D-09：進入 IN_CONSULTATION 後嚴禁改掛或退掛 -> 409 REGISTRATION_IN_CONSULTATION_LOCKED
            await harness.set_registration_status(
                UUID(reg_p2["id"]), RegistrationStatus.IN_CONSULTATION
            )
            assert (
                await reception.post(
                    f"/api/v1/registrations/{reg_p2['id']}/reschedule",
                    json={"targetSessionId": sc},
                    headers=CSRF_HEADERS,
                )
            ).json()["code"] == "REGISTRATION_IN_CONSULTATION_LOCKED"
            assert (
                await reception.post(
                    f"/api/v1/registrations/{reg_p2['id']}/cancel",
                    json={"reason": "試圖退掛看診中"},
                    headers=CSRF_HEADERS,
                )
            ).json()["code"] == "REGISTRATION_IN_CONSULTATION_LOCKED"
    finally:
        await harness.close()


# 測試原因／保護點（TC-017、02_03/D-10）：
# 端對端驗證角色權限隔離（護理師唯讀、純藥師與平台 403）、TC-017 掛號詳情之臨床背景顯隱能力旗標、
# 以及安全稽核紀錄（REGISTRATION_CREATED／REGISTRATION_RESCHEDULED／REGISTRATION_CANCELLED）對 Owner/Admin 可見且零臨床明文。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-05、T-09
async def test_registration_rbac_clinical_background_flags_and_audit_logs_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        fx = await _bootstrap_registration_fixture(harness)
        today = today_taipei()

        async with (
            _login_clinic(
                harness, email="admin@medhub.local", password="AdminPassword123!"
            ) as admin,
            _login_clinic(
                harness, email="reception@medhub.local", password="ReceptionPassword123!"
            ) as reception,
            _login_clinic(
                harness, email="nurse@medhub.local", password="NursePassword123!"
            ) as nurse,
            _login_clinic(
                harness, email="pharmacist@medhub.local", password="PharmacistPassword123!"
            ) as pharmacist,
            _login_clinic(
                harness, email="owner@medhub.local", password="OwnerPassword123!"
            ) as owner,
        ):
            s1_id = (
                await admin.post(
                    "/api/v1/schedule/sessions",
                    json={
                        "sessionDate": today.isoformat(),
                        "roomId": fx["room1_id"],
                        "practitionerId": str(fx["owner_id"]),
                        "shiftTemplateId": fx["morning_id"],
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()["item"]["id"]
            s2_id = (
                await admin.post(
                    "/api/v1/schedule/sessions",
                    json={
                        "sessionDate": today.isoformat(),
                        "roomId": fx["room2_id"],
                        "practitionerId": str(fx["dr_b_id"]),
                        "shiftTemplateId": fx["afternoon_id"],
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()["item"]["id"]

            # 櫃檯建立、改掛、退掛一次走完產生 3 筆稽核事件
            reg = (
                await reception.post(
                    "/api/v1/registrations",
                    json={
                        "sessionId": s1_id,
                        "patientId": fx["p1_id"],
                        "registrationType": "APPOINTMENT",
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()
            reg_id = reg["id"]

            assert (
                await reception.post(
                    f"/api/v1/registrations/{reg_id}/reschedule",
                    json={"targetSessionId": s2_id, "reason": "改約下午"},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200

            # 1. 護理師具 QUEUE_MANAGE 可讀清單與詳情（canManageRegistration=False、canViewClinicalBackground=True、canEditClinicalBackground=True）
            # 但無 REGISTRATION_MANAGE 寫入回 403
            nurse_list = await nurse.get("/api/v1/registrations", params={"sessionId": s2_id})
            assert nurse_list.status_code == 200
            nurse_detail = (await nurse.get(f"/api/v1/registrations/{reg_id}")).json()
            assert nurse_detail["canManageRegistration"] is False
            assert nurse_detail["canViewClinicalBackground"] is True
            assert nurse_detail["canEditClinicalBackground"] is True
            assert nurse_detail["canViewAllergies"] is True

            nurse_write = await nurse.post(
                "/api/v1/registrations",
                json={
                    "sessionId": s1_id,
                    "patientId": fx["p2_id"],
                    "registrationType": "WALK_IN",
                },
                headers=CSRF_HEADERS,
            )
            assert nurse_write.status_code == 403

            # 2. TC-017：櫃檯詳情依預設權限（RECEPTIONIST 無 PATIENT_CLINICAL_BACKGROUND_READ）回 canViewClinicalBackground=False；
            # 院長（DOCTOR）回 canViewClinicalBackground=True & canEditClinicalBackground=True
            rec_detail = (await reception.get(f"/api/v1/registrations/{reg_id}")).json()
            assert rec_detail["canManageRegistration"] is True
            assert rec_detail["canViewClinicalBackground"] is False
            assert rec_detail["canEditClinicalBackground"] is False

            owner_detail = (await owner.get(f"/api/v1/registrations/{reg_id}")).json()
            assert owner_detail["canViewClinicalBackground"] is True
            assert owner_detail["canEditClinicalBackground"] is True

            # 3. 純藥師無三項掛號權限 -> 讀寫皆 403
            assert (
                await pharmacist.get(
                    "/api/v1/registrations/sessions",
                    params={"startDate": today.isoformat(), "endDate": today.isoformat()},
                )
            ).status_code == 403
            assert (await pharmacist.get("/api/v1/registrations")).status_code == 403

            # 4. 退掛並檢核安全稽核事件（Owner 與 Admin 皆可見、且零過敏原明文）
            assert (
                await reception.post(
                    f"/api/v1/registrations/{reg_id}/cancel",
                    json={"reason": "稽核測試退掛"},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200

            audit_resp = await admin.get("/api/v1/audit-logs", params={"pageSize": 50})
            assert audit_resp.status_code == 200
            event_types = {item["eventType"] for item in audit_resp.json()["items"]}
            assert "REGISTRATION_CREATED" in event_types
            assert "REGISTRATION_RESCHEDULED" in event_types
            assert "REGISTRATION_CANCELLED" in event_types
            assert "Penicillin" not in audit_resp.text

        # 5. 平台管理員呼叫診所掛號 API -> 403 隔離
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=harness.app),
            base_url="http://testserver",
        ) as platform:
            plat_login = await platform.post(
                "/api/v1/platform/auth/login",
                json={"email": harness.platform_email, "password": harness.platform_password},
                headers=CSRF_HEADERS,
            )
            assert plat_login.status_code == 200
            assert (await platform.get("/api/v1/registrations")).status_code == 403
    finally:
        await harness.close()
