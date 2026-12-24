from medhub_api.common.security.credential_hasher import CredentialHasher
from medhub_api.common.security.password_hasher import PasswordHasher


# 測試原因／保護點：確保 PasswordHasher 使用 Argon2id 隨機鹽非阻塞雜湊並正確區分對錯密碼，且一次性臨時密碼長度 >= 12、不含易混淆字元 0/O/1/l/I。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #2.1
async def test_password_hasher_argon2id_and_temp_password() -> None:
    hasher = PasswordHasher()
    hash_a = await hasher.hash_password("ClinicPass123!")
    hash_b = await hasher.hash_password("ClinicPass123!")

    assert hash_a.startswith("$argon2id$")
    assert hash_a != hash_b  # 隨機鹽確保同密碼不同雜湊
    assert await hasher.verify_password("ClinicPass123!", hash_a) is True
    assert await hasher.verify_password("WrongPassword!", hash_a) is False

    temp_passwords = {hasher.generate_temporary_password() for _ in range(20)}
    assert len(temp_passwords) == 20  # 高熵不重複
    for pwd in temp_passwords:
        assert len(pwd) >= 12
        for ambiguous in ("0", "O", "1", "l", "I"):
            assert ambiguous not in pwd


# 測試原因／保護點：確保員工卡號經前後空白標準化後產生一致 64 碼 HMAC-SHA256 雜湊，且 display_hint 僅露末 4 碼絕不洩漏完整原卡號。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #2.1
def test_credential_hasher_normalization_hmac_and_masking() -> None:
    hasher = CredentialHasher(secret="unit-test-hmac-secret-key-32-bytes!!")
    raw_with_spaces = "  BADGE-2026-987654  \n"
    clean_raw = "BADGE-2026-987654"

    digest_a = hasher.hash_code(raw_with_spaces)
    digest_b = hasher.hash_code(clean_raw)
    assert digest_a == digest_b
    assert len(digest_a) == 64

    hint = hasher.build_display_hint(raw_with_spaces)
    assert hint == "****7654"
    assert "BADGE-2026" not in hint
