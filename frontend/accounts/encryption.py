import os
from cryptography.fernet import Fernet


def get_fernet():
    """Get Fernet instance with encryption key from environment"""
    key = os.getenv('ENCRYPTION_KEY')
    if not key:
        raise ValueError("ENCRYPTION_KEY not found in environment variables")
    # Clean key: remove quotes and whitespace
    key = key.strip().strip('"').strip("'")
    return Fernet(key.encode())


def encrypt_value(plain_text: str) -> str:
    """Encrypt a plain text value"""
    if not plain_text:
        return plain_text
    fernet = get_fernet()
    encrypted = fernet.encrypt(plain_text.encode())
    return encrypted.decode()


def decrypt_value(encrypted_text: str) -> str:
    """Decrypt an encrypted value"""
    if not encrypted_text:
        return encrypted_text
    try:
        fernet = get_fernet()
        decrypted = fernet.decrypt(encrypted_text.encode())
        return decrypted.decode()
    except Exception:
        # Return original if decryption fails (for unencrypted legacy data)
        return encrypted_text


def mask_value(value: str, visible_chars: int = 4) -> str:
    """Mask a value, showing only first few characters"""
    if not value or len(value) <= visible_chars:
        return "****"
    return value[:visible_chars] + "****"
