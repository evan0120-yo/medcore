from enum import StrEnum


class ClinicRole(StrEnum):
    """診所層角色列舉（單一帳號可同時擁有多個角色，權限採聯集計算）。"""

    CLINIC_OWNER = "CLINIC_OWNER"
    ADMIN = "ADMIN"
    DOCTOR = "DOCTOR"
    NURSE = "NURSE"
    PHARMACIST = "PHARMACIST"
    RECEPTIONIST = "RECEPTIONIST"
