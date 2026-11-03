import pytest
from app.security import (
    hash_id_card,
    encrypt_id_card,
    decrypt_id_card,
    mask_id_card,
    mask_name,
    verify_password,
    get_password_hash,
    generate_qr_token,
    verify_qr_token,
    constant_time_compare,
    perform_dummy_compare
)

def test_hmac_and_aes_encryption():
    raw_id = "110101199003072345"
    h1 = hash_id_card(raw_id)
    h2 = hash_id_card(raw_id)
    assert h1 == h2
    assert len(h1) == 64

    enc = encrypt_id_card(raw_id)
    assert enc != raw_id
    dec = decrypt_id_card(enc)
    assert dec == raw_id

def test_masking():
    assert mask_id_card("110101199003072345") == "110101********2345"
    assert mask_id_card("E1234567") == "E1****67"
    assert mask_name("张三") == "张*"
    assert mask_name("诸葛孔明") == "诸**明"

def test_qr_token_generation_and_expiry():
    token = generate_qr_token(record_id=123, cert_no="G2024001", expires_hours=1)
    is_valid, payload = verify_qr_token(token)
    assert is_valid is True
    assert payload["id"] == 123
    assert payload["cert_no"] == "G2024001"

def test_password_hashing():
    pwd = "AdminSecurePassword123!"
    hashed = get_password_hash(pwd)
    assert verify_password(pwd, hashed) is True
    assert verify_password("WrongPassword", hashed) is False

def test_constant_time_compare_and_dummy():
    assert constant_time_compare("abc", "abc") is True
    assert constant_time_compare("abc", "abd") is False
    # 验证无论是否命中，Dummy Compare 均可正常执行且不抛异常
    perform_dummy_compare("dummy_hash", "张三")
