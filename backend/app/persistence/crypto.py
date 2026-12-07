import hashlib

from cryptography.fernet import Fernet, MultiFernet


class Crypto:
    """Encrypts with the first key and decrypts with any of them."""

    def __init__(self, keys: list[str]) -> None:
        if not keys:
            raise ValueError("At least one encryption key is required")
        self._fernet = MultiFernet([Fernet(key) for key in keys])
        # Stored next to ciphertext to show which rows still use an older key.
        self.key_id = hashlib.sha256(keys[0].encode()).hexdigest()[:8]

    def encrypt(self, text: str) -> str:
        return self._fernet.encrypt(text.encode()).decode()

    def decrypt(self, token: str) -> str:
        return self._fernet.decrypt(token.encode()).decode()

    def rotate(self, token: str) -> str:
        return self._fernet.rotate(token.encode()).decode()
