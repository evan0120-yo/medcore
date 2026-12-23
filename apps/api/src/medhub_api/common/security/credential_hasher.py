import hashlib
import hmac


class CredentialHasher:
    """員工卡／實體憑證標準化、HMAC-SHA256 雜湊與末 4 碼遮罩產生器（對齊 01_02/D-05）。"""

    def __init__(self, secret: str) -> None:
        self._secret_bytes = secret.encode("utf-8")

    @staticmethod
    def normalize(raw_code: str) -> str:
        """移除 USB 刷卡機掃入常見之前後空白與換行字元。"""
        return raw_code.strip()

    def hash_code(self, raw_code: str) -> str:
        """計算標準化卡號之 HMAC-SHA256 Hex 摘要（64 字元，絕不明文落庫）。"""
        normalized = self.normalize(raw_code)
        return hmac.new(
            self._secret_bytes,
            normalized.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def build_display_hint(self, raw_code: str) -> str:
        """僅保留末 4 碼作為後台辨識提示（如 ****1234），絕不揭露完整原始卡號。"""
        normalized = self.normalize(raw_code)
        if not normalized:
            return "****"
        suffix = normalized[-4:] if len(normalized) >= 4 else normalized
        return f"****{suffix}"
