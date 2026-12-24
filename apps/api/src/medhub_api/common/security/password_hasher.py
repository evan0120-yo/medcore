import asyncio
import secrets

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

# 去除易混淆字元 0/O/1/l/I，兼顧高熵與醫護現場口頭／紙本轉交辨識度（對齊 01_02/D-17）
_TEMP_PASSWORD_UPPER = "ABCDEFGHJKLMNPQRSTUVWXYZ"
_TEMP_PASSWORD_LOWER = "abcdefghijkmnopqrstuvwxyz"
_TEMP_PASSWORD_DIGITS = "23456789"
_TEMP_PASSWORD_ALPHABET = _TEMP_PASSWORD_UPPER + _TEMP_PASSWORD_LOWER + _TEMP_PASSWORD_DIGITS

MIN_PASSWORD_LENGTH = 8


class PasswordHasher:
    """封裝 pwdlib[argon2]（Argon2id）並以 asyncio.to_thread 非阻塞執行（對齊 01_02/D-02）。"""

    def __init__(self) -> None:
        self._hasher = PasswordHash((Argon2Hasher(),))

    def hash_password_sync(self, plain_password: str) -> str:
        """同步計算 Argon2id 雜湊（供部署初始化腳本或 thread pool 內部使用）。"""
        return self._hasher.hash(plain_password)

    def verify_password_sync(self, plain_password: str, password_hash: str) -> bool:
        """同步驗證密碼與 Argon2id 雜湊是否相符。"""
        try:
            return self._hasher.verify(plain_password, password_hash)
        except Exception:
            return False

    async def hash_password(self, plain_password: str) -> str:
        """將 memory-hard 之 Argon2id 雜湊移出 event loop 避免阻塞高併發請求。"""
        return await asyncio.to_thread(self.hash_password_sync, plain_password)

    async def verify_password(self, plain_password: str, password_hash: str) -> bool:
        """於 thread pool 非阻塞比對密碼與雜湊。"""
        return await asyncio.to_thread(self.verify_password_sync, plain_password, password_hash)

    @staticmethod
    def generate_temporary_password(length: int = 12) -> str:
        """以密碼學安全 secrets 產生無混淆字元一次性臨時密碼（預設 12 碼，對齊 D-17）。"""
        effective_length = max(length, 12)
        # 至少包含大小寫字母與數字各 1 碼，其餘由全字元集隨機抽選後以 SystemRandom 洗牌
        chars = [
            secrets.choice(_TEMP_PASSWORD_UPPER),
            secrets.choice(_TEMP_PASSWORD_LOWER),
            secrets.choice(_TEMP_PASSWORD_DIGITS),
            *(secrets.choice(_TEMP_PASSWORD_ALPHABET) for _ in range(effective_length - 3)),
        ]
        secrets.SystemRandom().shuffle(chars)
        return "".join(chars)
