import base64
import hashlib
import hmac
import os
import time
from typing import Tuple, Dict, Any
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from passlib.context import CryptContext
import jwt
from app.config import get_settings

settings = get_settings()

# Argon2id 主力（抗 GPU 爆破），Bcrypt 兼容兜底
pwd_context = CryptContext(
    schemes=["argon2", "bcrypt"],
    deprecated="auto",
    argon2__memory_cost=65536,  # 64MB
    argon2__time_cost=3,        # 3 iterations
    argon2__parallelism=4,      # 4 threads
    bcrypt__rounds=12
)

# 1. 身份证 HMAC 盲哈希（抗枚举撞库）
def hash_id_card(id_card: str) -> str:
    cleaned = id_card.strip().upper()
    key = settings.HMAC_SECRET_KEY.encode("utf-8")
    return hmac.new(key, cleaned.encode("utf-8"), hashlib.sha256).hexdigest()

# 2. 身份证 AES-256-GCM 加密存储与解密
def _get_aes_key() -> bytes:
    key_bytes = settings.AES_SECRET_KEY.encode("utf-8")
    return hashlib.sha256(key_bytes).digest()  # 保证 32 字节 Key

def encrypt_id_card(id_card: str) -> str:
    cleaned = id_card.strip().upper().encode("utf-8")
    aesgcm = AESGCM(_get_aes_key())
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, cleaned, None)
    return base64.b64encode(nonce + ciphertext).decode("utf-8")

def decrypt_id_card(encrypted_str: str) -> str:
    data = base64.b64decode(encrypted_str.encode("utf-8"))
    nonce = data[:12]
    ciphertext = data[12:]
    aesgcm = AESGCM(_get_aes_key())
    decrypted = aesgcm.decrypt(nonce, ciphertext, None)
    return decrypted.decode("utf-8")

# 3. 敏感信息脱敏算法
def mask_id_card(id_card: str) -> str:
    s = id_card.strip()
    if len(s) == 18:
        return s[:6] + "********" + s[-4:]
    if len(s) > 4:
        return s[:2] + "*" * (len(s) - 4) + s[-2:]
    return "*" * len(s)

def mask_name(name: str) -> str:
    s = name.strip()
    if len(s) <= 1:
        return s
    if len(s) == 2:
        return s[0] + "*"
    return s[0] + "*" * (len(s) - 2) + s[-1]

# 4. 常量时间安全比对与空结果路径盲化（Anti-Timing Attack）
def constant_time_compare(val1: str, val2: str) -> bool:
    return hmac.compare_digest(val1.strip().encode("utf-8"), val2.strip().encode("utf-8"))

DUMMY_SALTED_HASH = hashlib.sha256(b"FIXED_DUMMY_TARGET_FOR_BLIND_TIMING").hexdigest()

def perform_dummy_compare(input_id_hash: str, input_name: str) -> None:
    """当 DB 未查到记录时执行等效哈希与比对操作，消除时序差异。"""
    hmac.compare_digest(DUMMY_SALTED_HASH.encode("utf-8"), input_id_hash.strip().encode("utf-8"))
    hmac.compare_digest(b"DUMMY_NAME_PADDING", input_name.strip().encode("utf-8"))

# 5. 管理员密码处理
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

# CSRF 防护 Token（双重 Cookie 提交模式）
def generate_csrf_token() -> str:
    return os.urandom(32).hex()

# 6. 二维码防篡改直通 Token
def generate_qr_token(record_id: int, cert_no: str, expires_hours: int = 24) -> str:
    expire = int(time.time()) + (expires_hours * 3600)
    payload = {
        "id": record_id,
        "cert_no": cert_no,
        "exp": expire,
        "iat": int(time.time()),
        "nonce": os.urandom(8).hex()
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")

def verify_qr_token(token: str) -> Tuple[bool, Dict[str, Any]]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        return True, payload
    except Exception:
        return False, {}
