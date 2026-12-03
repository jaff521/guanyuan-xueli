from datetime import datetime, timezone
from sqlalchemy import Column, Integer, BigInteger, String, Text, SmallInteger, Boolean, DateTime
from app.database import Base


def utc_now() -> datetime:
    """UTC naive 时间戳，替代已弃用的 datetime.utcnow()（Python 3.12+ 弃用）。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)

class EducationRecord(Base):
    __tablename__ = "education_records"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(64), nullable=False)                         # 在证书编号单行命中后内存比对，无需死索引
    id_card_hash = Column(String(64), nullable=False)                 # HMAC-SHA256 盲哈希（内存比对，无需死索引）
    id_card_enc = Column(String(255), nullable=False)                # AES-256-GCM 密文
    certificate_no = Column(String(64), unique=True, nullable=False, index=True) # 唯一索引起始定位点
    gender = Column(String(10), nullable=True)
    birth_date = Column(String(10), nullable=True)                   # YYYY-MM-DD
    institution_name = Column(String(128), nullable=False)
    major = Column(String(128), nullable=True)
    education_level = Column(String(32), nullable=True)
    study_type = Column(String(32), nullable=True)
    duration_years = Column(String(16), nullable=True)
    examining_body = Column(String(128), nullable=True)
    admission_date = Column(String(10), nullable=True)                # YYYY-MM-DD
    graduation_date = Column(String(10), nullable=True)               # YYYY-MM-DD
    conclusion = Column(String(32), nullable=True)
    photo_url = Column(String(255), nullable=True)
    status = Column(SmallInteger, default=1, nullable=False)         # 1: 有效, 0: 作废软删除（全面软删除，禁止物理删除）
    remark = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

class AdminUser(Base):
    __tablename__ = "admin_users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)               # Argon2id / Bcrypt
    role = Column(String(32), default="admin", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    failed_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime, nullable=True)
    last_login_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

class QueryLog(Base):
    __tablename__ = "query_logs"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    log_type = Column(String(32), default="public_query", nullable=False) # 'public_query' / 'admin_export'
    query_name_mask = Column(String(64), nullable=False)
    query_id_card_mask = Column(String(32), nullable=False)
    query_cert_no = Column(String(64), nullable=False)
    is_matched = Column(Boolean, nullable=False)
    export_count = Column(Integer, default=0, nullable=False)
    client_ip = Column(String(64), nullable=False)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

class SystemConfig(Base):
    __tablename__ = "system_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    config_key = Column(String(64), unique=True, nullable=False, index=True)
    config_value = Column(Text, nullable=False)
    description = Column(String(255), nullable=True)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)
