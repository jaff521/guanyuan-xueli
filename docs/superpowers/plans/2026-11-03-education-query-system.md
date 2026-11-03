# 学历/证书查询系统实施计划 (Implementation Plan)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建对标参考站点（`http://wdpxxx.wmnr.cn/`）的高可用、生产级、防暴力撞库与时序攻击的学历证书在线核验查询系统与管理员后台。

**Architecture:** 基于 Python 3.9+ / FastAPI 构建异步服务层，SQLAlchemy 2.0 ORM + SQLite (WAL 模式) 实现持久化；采用敏感信息盲哈希（HMAC-SHA256）与密文存储（AES-256-GCM），配合 Nginx 反代安全标头、常量时间时序盲化（Dummy Compare）与 IP 信任链防护；前端采用轻量自适应纯 HTML5/CSS3/Jinja2 模板渲染，零前端打包依赖。

**Tech Stack:** Python 3.9+, FastAPI, Uvicorn, SQLAlchemy 2.0, Pydantic v2, OpenPyXL, Jinja2, Cryptography, PyJWT, Passlib/Bcrypt, Pytest.

---

## 目录与文件布局

```
guanyuan-xueli/
├── app/
│   ├── __init__.py
│   ├── config.py                 # 全局配置读取（环境变量、密钥、限流参数）
│   ├── database.py               # 数据库引擎、会话管理、WAL 模式自动启用
│   ├── models.py                 # EducationRecord, AdminUser, QueryLog, SystemConfig
│   ├── schemas.py                # Pydantic 校验 Schema（三要素白名单、录入模型）
│   ├── security.py               # HMAC盲哈希、AES-GCM加密解密、时序盲化Dummy比对、Bcrypt密码、QR Token
│   ├── seed.py                   # 数据库开箱初始化与超管账号 Seed 脚本
│   ├── services/
│   │   ├── __init__.py
│   │   ├── query_service.py      # 三要素严格核验业务逻辑与审计日志
│   │   └── excel_service.py      # Excel 5000行流式读取、Upsert冲突处理与数据清洗
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── public.py             # 前台公众核验路由（首页、查询、结果、QR直通）
│   │   └── admin.py              # 后台管理路由（登录、CRUD、Excel导入、配置）
│   ├── middleware.py             # 真实 IP 信任链、令牌桶限流、OWASP 安全标头 (CSP/X-Frame-Options: DENY)
│   ├── static/
│   │   ├── css/
│   │   │   └── style.css         # 对标原站的蓝白视觉规范与移动端/PC双列流式卡片
│   │   └── js/
│   │       └── main.js           # 前端合规校验、打印证明、防重复提交
│   └── templates/
│       ├── base.html             # 基础骨架模板
│       ├── index.html            # 查询首页（三要素表单、合规同意勾选）
│       ├── result.html           # 结果页（卡片双列流、水印、签名二维码）
│       ├── empty.html            # 统一未查到空状态页
│       └── admin/
│           ├── login.html        # 管理员登录页
│           └── dashboard.html    # 控制台、证书列表、Excel导入、日志查看
├── tests/
│   ├── __init__.py
│   ├── conftest.py               # Pytest 共享 fixture（内存数据库、测试客户端）
│   ├── test_security.py          # 加密解密、盲哈希、Dummy对比与Token测试
│   ├── test_query_service.py     # 三要素查询与时序一致性测试
│   ├── test_excel_service.py     # Excel 导入、字段清洗与 Upsert 覆盖测试
│   ├── test_public_routes.py     # 前台页面路由与防枚举测试
│   └── test_admin_routes.py      # 后台登录防爆破、CRUD及Token鉴权测试
├── data/                         # SQLite 数据库与上传目录（gitignored）
├── requirements.txt
└── README.md
```

---

### Task 1: 项目骨架与环境基础配置

**Files:**
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `app/__init__.py`
- Create: `app/config.py`
- Create: `tests/__init__.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: 编写配置文件单元测试**

```python
# tests/test_config.py
from app.config import get_settings

def test_settings_default_values():
    settings = get_settings()
    assert settings.APP_NAME == "学历证书全国核验查询系统"
    assert settings.RATE_LIMIT_PER_MINUTE == 20
    assert len(settings.HMAC_SECRET_KEY) >= 16
    assert len(settings.AES_SECRET_KEY) >= 16
```

- [ ] **Step 2: 运行测试以确认失败**

Run: `pytest tests/test_config.py -v`  
Expected: FAIL (ModuleNotFoundError: No module named 'app')

- [ ] **Step 3: 编写依赖配置与环境代码**

```text
# requirements.txt
fastapi>=0.110.0,<1.0.0
uvicorn[standard]>=0.28.0,<1.0.0
sqlalchemy>=2.0.25,<3.0.0
pydantic>=2.6.0,<3.0.0
pydantic-settings>=2.2.0,<3.0.0
jinja2>=3.1.3,<4.0.0
python-multipart>=0.0.9,<1.0.0
cryptography>=42.0.0,<43.0.0
passlib[bcrypt,argon2]>=1.7.4,<2.0.0
argon2-cffi>=23.1.0,<24.0.0
pyjwt>=2.8.0,<3.0.0
openpyxl>=3.1.2,<4.0.0
pillow>=10.2.0,<11.0.0
qrcode[pil]>=7.4.2,<8.0.0
pytest>=8.0.0,<9.0.0
httpx>=0.27.0,<1.0.0
```

```gitignore
# .gitignore
__pycache__/
*.py[cod]
*$py.class
.venv/
venv/
*.db
*.sqlite3
data/
uploads/
.env
.pytest_cache/
.DS_Store
```

```python
# app/__init__.py
"""Education Certificate Query System Package."""
__version__ = "1.3.0"
```

```python
# app/config.py
import os
from functools import lru_cache
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    APP_NAME: str = "学历证书全国核验查询系统"
    APP_SUBTITLE: str = "National Inquiry System for Certificates"
    DEBUG: bool = False
    
    # 数据库配置
    DATABASE_URL: str = "sqlite:///./data/education.db"
    
    # 安全密钥（生产环境强制从环境变量注入）
    SECRET_KEY: str = os.getenv("SECRET_KEY", "super-secret-jwt-key-change-in-prod-12345678")
    HMAC_SECRET_KEY: str = os.getenv("HMAC_SECRET_KEY", "hmac-secret-pepper-key-for-blind-hash-32bytes!")
    AES_SECRET_KEY: str = os.getenv("AES_SECRET_KEY", "aes-gcm-secret-key-32bytes-long!!")
    
    # 限流与安全
    RATE_LIMIT_PER_MINUTE: int = 20
    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 30
    
    # 凭证生命周期
    QR_TOKEN_EXPIRE_HOURS: int = 24
    QUERY_LOG_RETENTION_DAYS: int = 180
    
    # 真实 IP 信任代理（默认仅信任回环地址）
    TRUSTED_PROXIES: list = ["127.0.0.1", "::1"]

    class Config:
        env_file = ".env"
        extra = "allow"

@lru_cache()
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 4: 运行测试验证通过**

Run: `pytest tests/test_config.py -v`  
Expected: PASS

- [ ] **Step 5: 提交基础架构代码**

```bash
git add requirements.txt .gitignore app/ tests/
git commit -m "feat: initialize project skeleton, dependencies and config"
```

---

### Task 2: 数据库引擎与数据模型 (ORM & SQLite WAL)

**Files:**
- Create: `app/database.py`
- Create: `app/models.py`
- Create: `tests/conftest.py`
- Create: `tests/test_models.py`

- [ ] **Step 1: 编写模型单元测试**

```python
# tests/test_models.py
from app.models import EducationRecord, AdminUser, SystemConfig

def test_create_education_record(db_session):
    record = EducationRecord(
        certificate_no="G2024001",
        name="张三",
        id_card_hash="mock_hash_123",
        id_card_enc="mock_enc_123",
        institution_name="华东技术大学",
        major="计算机科学与技术",
        education_level="本科",
        study_type="普通全日制",
        conclusion="毕业",
        status=1
    )
    db_session.add(record)
    db_session.commit()
    
    fetched = db_session.query(EducationRecord).filter_by(certificate_no="G2024001").first()
    assert fetched is not None
    assert fetched.name == "张三"
    assert fetched.status == 1
```

- [ ] **Step 2: 运行测试以确认失败**

Run: `pytest tests/test_models.py -v`  
Expected: FAIL (fixture 'db_session' not found or models not defined)

- [ ] **Step 3: 编写数据库连接与数据模型**

```python
# tests/conftest.py
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
import app.models  # noqa: F401 - 确保所有数据模型完成注册

@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
```

```python
# app/database.py
import os
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import get_settings

settings = get_settings()

# 确保 SQLite 目录存在
if settings.DATABASE_URL.startswith("sqlite:///"):
    db_path = settings.DATABASE_URL.replace("sqlite:///", "")
    dir_name = os.path.dirname(db_path)
    if dir_name:
        os.makedirs(dir_name, exist_ok=True)

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
)

# 启用 SQLite WAL 模式（缓解并发读写锁竞争）
if settings.DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

```python
# app/models.py
from datetime import datetime
from sqlalchemy import Column, Integer, BigInt, String, Text, SmallInteger, Boolean, DateTime
from app.database import Base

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
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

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
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

class QueryLog(Base):
    __tablename__ = "query_logs"

    id = Column(BigInt, primary_key=True, index=True, autoincrement=True)
    log_type = Column(String(32), default="public_query", nullable=False) # 'public_query' / 'admin_export'
    query_name_mask = Column(String(64), nullable=False)
    query_id_card_mask = Column(String(32), nullable=False)
    query_cert_no = Column(String(64), nullable=False)
    is_matched = Column(Boolean, nullable=False)
    export_count = Column(Integer, default=0, nullable=False)
    client_ip = Column(String(64), nullable=False)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

class SystemConfig(Base):
    __tablename__ = "system_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    config_key = Column(String(64), unique=True, nullable=False, index=True)
    config_value = Column(Text, nullable=False)
    description = Column(String(255), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

- [ ] **Step 4: 运行测试验证通过**

Run: `pytest tests/test_models.py -v`  
Expected: PASS

- [ ] **Step 5: 提交数据库模块代码**

```bash
git add app/database.py app/models.py tests/conftest.py tests/test_models.py
git commit -m "feat: implement database engine with SQLite WAL and core data models"
```

---

### Task 3: 核心密码学与安全服务模块 (HMAC, AES-GCM, Dummy Compare, QR Token)

**Files:**
- Create: `app/security.py`
- Create: `tests/test_security.py`

- [ ] **Step 1: 编写安全模块单元测试**

```python
# tests/test_security.py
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

def test_dummy_compare_execution():
    # 验证无论是否命中，Dummy Compare 均可正常执行且不抛异常
    perform_dummy_compare("dummy_hash", "张三")
```

- [ ] **Step 2: 运行测试以确认失败**

Run: `pytest tests/test_security.py -v`  
Expected: FAIL (ModuleNotFoundError: No module named 'app.security')

- [ ] **Step 3: 编写核心安全模块实现**

```python
# app/security.py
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
    return hmac.compare_digest(val1.strip(), val2.strip())

DUMMY_SALTED_HASH = hashlib.sha256(b"FIXED_DUMMY_TARGET_FOR_BLIND_TIMING").hexdigest()

def perform_dummy_compare(input_id_hash: str, input_name: str) -> None:
    """当 DB 未查到记录时执行等效哈希与比对操作，消除时序差异。"""
    hmac.compare_digest(DUMMY_SALTED_HASH, input_id_hash)
    hmac.compare_digest("DUMMY_NAME_PADDING", input_name)

# 5. 管理员密码处理
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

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
```

- [ ] **Step 4: 运行测试验证通过**

Run: `pytest tests/test_security.py -v`  
Expected: PASS

- [ ] **Step 5: 提交安全模块代码**

```bash
git add app/security.py tests/test_security.py
git commit -m "feat: implement cryptographic utilities with HMAC blind hash, AES-GCM, and timing blind dummy compare"
```

---

### Task 4: 数据库初始化与管理员开箱 Seed 机制

**Files:**
- Create: `app/seed.py`
- Create: `tests/test_seed.py`

- [ ] **Step 1: 编写 Seed 单元测试**

```python
# tests/test_seed.py
from app.seed import init_database
from app.models import AdminUser, SystemConfig

def test_init_database(db_session, monkeypatch):
    # 测试首次执行能自动创建超管和默认配置
    monkeypatch.setenv("ADMIN_USER", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "SuperPass123!")
    
    init_database(db_session)
    admin = db_session.query(AdminUser).filter_by(username="admin").first()
    assert admin is not None
    assert admin.role == "super_admin"

    config = db_session.query(SystemConfig).filter_by(config_key="system_title").first()
    assert config is not None
```

- [ ] **Step 2: 运行测试以确认失败**

Run: `pytest tests/test_seed.py -v`  
Expected: FAIL (ModuleNotFoundError: No module named 'app.seed')

- [ ] **Step 3: 编写 Seed 实现代码**

```python
# app/seed.py
import os
from sqlalchemy.orm import Session
from app.models import AdminUser, SystemConfig
from app.security import get_password_hash
from app.config import get_settings

settings = get_settings()

DEFAULT_CONFIGS = {
    "system_title": (settings.APP_NAME, "前台展示系统名称"),
    "system_subtitle": (settings.APP_SUBTITLE, "前台副标题"),
    "footer_text": ("全国职业技能与学历证书数据核验中心 版权所有", "底部版权信息"),
    "query_notice": ("本系统提供权威证书真伪查验服务，请务必核对输入的姓名、证件号码与证书编号。", "查询须知提示"),
    "rate_limit_per_minute": (str(settings.RATE_LIMIT_PER_MINUTE), "单IP每分钟访问上限")
}

def init_database(db: Session) -> None:
    admin_user = os.getenv("ADMIN_USER", "admin")
    admin_pass = os.getenv("ADMIN_PASSWORD", "Admin@2026!ChangeMe")

    existing_admin = db.query(AdminUser).filter_by(username=admin_user).first()
    if not existing_admin:
        new_admin = AdminUser(
            username=admin_user,
            password_hash=get_password_hash(admin_pass),
            role="super_admin",
            is_active=True
        )
        db.add(new_admin)

    for key, (val, desc) in DEFAULT_CONFIGS.items():
        existing_cfg = db.query(SystemConfig).filter_by(config_key=key).first()
        if not existing_cfg:
            cfg = SystemConfig(config_key=key, config_value=val, description=desc)
            db.add(cfg)

    db.commit()

if __name__ == "__main__":
    from app.database import Base, engine, SessionLocal
    Base.metadata.create_all(engine)
    session = SessionLocal()
    try:
        init_database(session)
        print("✅ Database successfully initialized with seeds.")
    finally:
        session.close()
```

- [ ] **Step 4: 运行测试验证通过**

Run: `pytest tests/test_seed.py -v`  
Expected: PASS

- [ ] **Step 5: 提交 Seed 模块代码**

```bash
git add app/seed.py tests/test_seed.py
git commit -m "feat: add database seeding and auto-admin initialization"
```

---

### Task 5: 三要素精确核验服务与审计日志 (Query Service)

**Files:**
- Create: `app/schemas.py`
- Create: `app/services/query_service.py`
- Create: `tests/test_query_service.py`

- [ ] **Step 1: 编写核验服务单元测试**

```python
# tests/test_query_service.py
from app.models import EducationRecord
from app.security import hash_id_card, encrypt_id_card
from app.services.query_service import verify_three_factors

def test_verify_three_factors_success(db_session):
    record = EducationRecord(
        certificate_no="CERT888",
        name="李四",
        id_card_hash=hash_id_card("310104199501011234"),
        id_card_enc=encrypt_id_card("310104199501011234"),
        institution_name="上海工程大学",
        major="软件工程",
        status=1
    )
    db_session.add(record)
    db_session.commit()

    is_matched, result = verify_three_factors(
        db=db_session,
        name="李四",
        id_card="310104199501011234",
        certificate_no="CERT888",
        client_ip="127.0.0.1",
        user_agent="pytest"
    )
    assert is_matched is True
    assert result.institution_name == "上海工程大学"

def test_verify_three_factors_mismatch_or_not_found(db_session):
    # 错误输入均返回一致的 False，且无异常
    is_matched, result = verify_three_factors(
        db=db_session,
        name="李四",
        id_card="WRONG_ID",
        certificate_no="CERT888",
        client_ip="127.0.0.1",
        user_agent="pytest"
    )
    assert is_matched is False
    assert result is None
```

- [ ] **Step 2: 运行测试以确认失败**

Run: `pytest tests/test_query_service.py -v`  
Expected: FAIL (ModuleNotFoundError: No module named 'app.services.query_service')

- [ ] **Step 3: 编写 Schema 校验与核验服务实现**

```python
# app/schemas.py
import re
from typing import Optional
from pydantic import BaseModel, Field, field_validator

class QueryRequestSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=50, description="姓名")
    id_card: str = Field(..., min_length=4, max_length=30, description="证件号码")
    certificate_no: str = Field(..., min_length=4, max_length=64, description="证书编号")
    consent: Optional[bool] = Field(True, description="个人信息查询须知同意确认")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        s = v.strip()
        # 允许汉字、英文和少数民族间隔符
        if not re.match(r"^[\u4e00-\u9fa5a-zA-Z·\s]{1,50}$", s):
            raise ValueError("姓名格式包含非法字符")
        return s

    @field_validator("certificate_no")
    @classmethod
    def validate_cert(cls, v: str) -> str:
        s = v.strip()
        if not re.match(r"^[a-zA-Z0-9\-_]{4,64}$", s):
            raise ValueError("证书编号格式无效")
        return s

class CertificateCreateSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    id_card: str = Field(..., min_length=4, max_length=30)
    certificate_no: str = Field(..., min_length=4, max_length=64)
    institution_name: str = Field(..., min_length=1, max_length=128)
    major: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[str] = None
    education_level: Optional[str] = None
    study_type: Optional[str] = None
    admission_date: Optional[str] = None
    graduation_date: Optional[str] = None
    conclusion: Optional[str] = "毕业"
    duration_years: Optional[str] = None
    examining_body: Optional[str] = None

class CertificateUpdateSchema(BaseModel):
    name: Optional[str] = None
    id_card: Optional[str] = None
    institution_name: Optional[str] = None
    major: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[str] = None
    education_level: Optional[str] = None
    study_type: Optional[str] = None
    admission_date: Optional[str] = None
    graduation_date: Optional[str] = None
    conclusion: Optional[str] = None
    duration_years: Optional[str] = None
    examining_body: Optional[str] = None
    status: Optional[int] = None
```

```python
# app/services/query_service.py
from typing import Tuple, Optional
from sqlalchemy.orm import Session
from app.models import EducationRecord, QueryLog
from app.security import (
    hash_id_card,
    mask_name,
    mask_id_card,
    constant_time_compare,
    perform_dummy_compare
)

def verify_three_factors(
    db: Session,
    name: str,
    id_card: str,
    certificate_no: str,
    client_ip: str,
    user_agent: str = ""
) -> Tuple[bool, Optional[EducationRecord]]:
    clean_name = name.strip()
    clean_cert = certificate_no.strip()
    computed_id_hash = hash_id_card(id_card)

    # 1. 唯一索引命中记录
    record = db.query(EducationRecord).filter(
        EducationRecord.certificate_no == clean_cert,
        EducationRecord.status == 1
    ).first()

    is_matched = False
    if record:
        # 常量时间验证姓名与证件哈希
        match_id = constant_time_compare(record.id_card_hash, computed_id_hash)
        match_name = constant_time_compare(record.name, clean_name)
        if match_id and match_name:
            is_matched = True
    else:
        # 空结果时序盲化（抹平分叉网络耗时差异）
        perform_dummy_compare(computed_id_hash, clean_name)

    # 2. 写入审计日志（脱敏存储）
    log = QueryLog(
        query_name_mask=mask_name(clean_name),
        query_id_card_mask=mask_id_card(id_card),
        query_cert_no=clean_cert,
        is_matched=is_matched,
        client_ip=client_ip,
        user_agent=user_agent[:250] if user_agent else ""
    )
    db.add(log)
    db.commit()

    return is_matched, (record if is_matched else None)
```

- [ ] **Step 4: 运行测试验证通过**

Run: `pytest tests/test_query_service.py -v`  
Expected: PASS

- [ ] **Step 5: 提交核验服务代码**

```bash
git add app/schemas.py app/services/query_service.py tests/test_query_service.py
git commit -m "feat: implement three-factor query service with timing blind dummy compare and masked audit logging"
```

---

### Task 6: Excel 批量导入导出与 Upsert 冲突合并引擎

**Files:**
- Create: `app/services/excel_service.py`
- Create: `tests/test_excel_service.py`

- [ ] **Step 1: 编写 Excel 服务单元测试**

```python
# tests/test_excel_service.py
import io
import openpyxl
from app.services.excel_service import import_education_excel, generate_excel_template

def test_generate_and_import_excel(db_session):
    # 1. 创建测试 Excel 内存流
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([
        "姓名*", "证件号码*", "证书编号*", "性别", "出生日期",
        "院校名称*", "专业名称", "学历层次", "学习形式",
        "入学日期", "毕业日期", "毕结业结论"
    ])
    ws.append([
        "王五", "110101199201012345", "CERT_EXCEL_01", "男", "1992-01-01",
        "北京理工大学", "软件工程", "本科", "普通全日制",
        "2010-09-01", "2014-07-01", "毕业"
    ])
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)

    # 2. 导入
    stats = import_education_excel(db_session, stream.read())
    assert stats["created"] == 1
    assert stats["errors"] == []

    # 3. 再次导入相同证书编号（验证 Upsert 覆盖更新）
    stream.seek(0)
    stats2 = import_education_excel(db_session, stream.read())
    assert stats2["updated"] == 1
```

- [ ] **Step 2: 运行测试以确认失败**

Run: `pytest tests/test_excel_service.py -v`  
Expected: FAIL (ModuleNotFoundError: No module named 'app.services.excel_service')

- [ ] **Step 3: 编写流式 Excel 解析与 Upsert 逻辑**

```python
# app/services/excel_service.py
import io
from typing import Dict, Any, List
import openpyxl
from sqlalchemy.orm import Session
from app.models import EducationRecord
from app.security import hash_id_card, encrypt_id_card

MAX_IMPORT_ROWS = 5000

def generate_excel_template() -> io.BytesIO:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "学历证书导入模板"
    headers = [
        "姓名*", "证件号码*", "证书编号*", "性别", "出生日期",
        "院校名称*", "专业名称", "学历层次", "学习形式",
        "入学日期", "毕业日期", "毕结业结论", "学制年限", "主考机构"
    ]
    ws.append(headers)
    ws.append([
        "示例张三", "110101199003072345", "G20240001", "男", "1990-03-07",
        "华东师范大学", "汉语言文学", "本科", "普通全日制",
        "2018-09-01", "2022-06-30", "毕业", "4年", "华东师范大学"
    ])
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream

def import_education_excel(db: Session, file_bytes: bytes) -> Dict[str, Any]:
    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
    ws = wb.active
    
    created_count = 0
    updated_count = 0
    errors: List[str] = []

    row_iterator = ws.iter_rows(values_only=True)
    try:
        header = next(row_iterator)
    except StopIteration:
        return {"created": 0, "updated": 0, "errors": ["Excel 文件为空或未包含数据行"]}

    for row_idx, row in enumerate(row_iterator, start=2):
        if row_idx - 1 > MAX_IMPORT_ROWS:
            errors.append(f"单次导入超出最大行数限制 ({MAX_IMPORT_ROWS} 行)，后续行已截断")
            break
        if not any(row):
            continue  # 跳过完全空行
        
        name = str(row[0]).strip() if row[0] is not None else ""
        id_card = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
        cert_no = str(row[2]).strip() if len(row) > 2 and row[2] is not None else ""
        institution = str(row[5]).strip() if len(row) > 5 and row[5] is not None else ""

        if not (name and id_card and cert_no and institution):
            errors.append(f"第 {row_idx} 行：缺少必填字段（姓名、证件号码、证书编号或院校名称）")
            continue

        gender = str(row[3]).strip() if len(row) > 3 and row[3] is not None else None
        birth_date = str(row[4]).strip() if len(row) > 4 and row[4] is not None else None
        major = str(row[6]).strip() if len(row) > 6 and row[6] is not None else None
        edu_level = str(row[7]).strip() if len(row) > 7 and row[7] is not None else None
        study_type = str(row[8]).strip() if len(row) > 8 and row[8] is not None else None
        adm_date = str(row[9]).strip() if len(row) > 9 and row[9] is not None else None
        grad_date = str(row[10]).strip() if len(row) > 10 and row[10] is not None else None
        conclusion = str(row[11]).strip() if len(row) > 11 and row[11] is not None else None
        duration = str(row[12]).strip() if len(row) > 12 and row[12] is not None else None
        examining = str(row[13]).strip() if len(row) > 13 and row[13] is not None else None

        id_hash = hash_id_card(id_card)
        id_enc = encrypt_id_card(id_card)

        existing = db.query(EducationRecord).filter_by(certificate_no=cert_no).first()
        if existing:
            existing.name = name
            existing.id_card_hash = id_hash
            existing.id_card_enc = id_enc
            existing.institution_name = institution
            existing.major = major
            existing.gender = gender
            existing.birth_date = birth_date
            existing.education_level = edu_level
            existing.study_type = study_type
            existing.admission_date = adm_date
            existing.graduation_date = grad_date
            existing.conclusion = conclusion
            existing.duration_years = duration
            existing.examining_body = examining
            existing.status = 1
            updated_count += 1
        else:
            rec = EducationRecord(
                name=name,
                id_card_hash=id_hash,
                id_card_enc=id_enc,
                certificate_no=cert_no,
                institution_name=institution,
                major=major,
                gender=gender,
                birth_date=birth_date,
                education_level=edu_level,
                study_type=study_type,
                admission_date=adm_date,
                graduation_date=grad_date,
                conclusion=conclusion,
                duration_years=duration,
                examining_body=examining,
                status=1
            )
            db.add(rec)
            created_count += 1

    db.commit()
    return {"created": created_count, "updated": updated_count, "errors": errors}
```

- [ ] **Step 4: 运行测试验证通过**

Run: `pytest tests/test_excel_service.py -v`  
Expected: PASS

- [ ] **Step 5: 提交 Excel 服务模块代码**

```bash
git add app/services/excel_service.py tests/test_excel_service.py
git commit -m "feat: implement streaming Excel import with upsert and template generation"
```

---

### Task 7: 安全中间件 (IP 信任链、令牌桶限流与 OWASP 响应标头)

**Files:**
- Create: `app/middleware.py`
- Create: `tests/test_middleware.py`

- [ ] **Step 1: 编写安全中间件单元测试**

```python
# tests/test_middleware.py
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.middleware import SecurityHeadersMiddleware, RateLimitMiddleware

def test_security_headers():
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)
    
    @app.get("/ping")
    def ping():
        return {"msg": "pong"}

    client = TestClient(app)
    res = client.get("/ping")
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in res.headers["content-security-policy"]
```

- [ ] **Step 2: 运行测试以确认失败**

Run: `pytest tests/test_middleware.py -v`  
Expected: FAIL (ModuleNotFoundError: No module named 'app.middleware')

- [ ] **Step 3: 编写安全与限流中间件实现**

```python
# app/middleware.py
import time
from collections import defaultdict
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from app.config import get_settings

settings = get_settings()

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        # 严格防御点击劫持与钓鱼套壳
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "frame-ancestors 'none';"
        )
        if not settings.DEBUG:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            if "server" in response.headers:
                del response.headers["server"]
        return response

def get_client_ip(request: Request) -> str:
    """真实 IP 信任链：仅在来自可信代理回环时读取 X-Forwarded-For。"""
    direct_ip = request.client.host if request.client else "127.0.0.1"
    if direct_ip in settings.TRUSTED_PROXIES:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip.strip()
    return direct_ip

class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.ip_buckets = defaultdict(list)
        self.blocked_ips = {}

    async def dispatch(self, request: Request, call_next):
        # 针对前台查询与后台登录进行严格频控与防爆破熔断
        if request.url.path in ["/query", "/admin/login"] and request.method == "POST":
            client_ip = get_client_ip(request)
            now = time.time()

            # 检查熔断封禁
            if client_ip in self.blocked_ips:
                unblock_time = self.blocked_ips[client_ip]
                if now < unblock_time:
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "请求异常频繁，已被临时封禁，请稍后重试"}
                    )
                else:
                    del self.blocked_ips[client_ip]

            # 令牌桶滚动清理
            history = self.ip_buckets[client_ip]
            self.ip_buckets[client_ip] = [t for t in history if now - t < 60]
            if len(self.ip_buckets[client_ip]) >= settings.RATE_LIMIT_PER_MINUTE:
                self.blocked_ips[client_ip] = now + 900  # 封禁 15 分钟
                return JSONResponse(
                    status_code=429,
                    content={"detail": "请求过于频繁，触发风控保护"}
                )
            self.ip_buckets[client_ip].append(now)

        return await call_next(request)
```

- [ ] **Step 4: 运行测试验证通过**

Run: `pytest tests/test_middleware.py -v`  
Expected: PASS

- [ ] **Step 5: 提交中间件模块代码**

```bash
git add app/middleware.py tests/test_middleware.py
git commit -m "feat: implement security headers and trusted proxy rate limiting middleware"
```

---

### Task 8: 前台公众查询 UI 与模板引擎 (1:1 对标参考站与合规闭环)

**Files:**
- Create: `app/static/css/style.css`
- Create: `app/static/js/main.js`
- Create: `app/templates/base.html`
- Create: `app/templates/index.html`
- Create: `app/templates/result.html`
- Create: `app/templates/empty.html`
- Create: `app/routers/public.py`
- Create: `tests/test_public_routes.py`

- [ ] **Step 1: 编写前台路由 HTTP 单元测试**

```python
# tests/test_public_routes.py
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routers.public import router
from app.database import get_db
from app.models import EducationRecord
from app.security import hash_id_card, encrypt_id_card, generate_qr_token

def test_home_page_rendering(db_session):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db_session

    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    assert "全国查询系统" in res.text
    assert "姓名" in res.text
    assert "证件号码" in res.text
    assert "证书编号" in res.text

def test_query_success_and_qr_token_verification(db_session):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db_session

    rec = EducationRecord(
        certificate_no="CERT_ROUTE_TEST",
        name="测试员",
        id_card_hash=hash_id_card("110101199001011234"),
        id_card_enc=encrypt_id_card("110101199001011234"),
        institution_name="测试学院",
        major="计算机",
        status=1
    )
    db_session.add(rec)
    db_session.commit()

    client = TestClient(app)
    # 1. 查询成功返回详情及二维码
    res = client.post("/query", data={
        "name": "测试员",
        "id_card": "110101199001011234",
        "certificate_no": "CERT_ROUTE_TEST"
    })
    assert res.status_code == 200
    assert "测试学院" in res.text
    assert "data:image/png;base64," in res.text

    # 2. 扫码 Token 直通查验
    token = generate_qr_token(rec.id, rec.certificate_no)
    res_qr = client.get(f"/verify?token={token}")
    assert res_qr.status_code == 200
    assert "官方直通签名认证" in res_qr.text
```

- [ ] **Step 2: 运行测试以确认失败**

Run: `pytest tests/test_public_routes.py -v`  
Expected: FAIL (ModuleNotFoundError: No module named 'app.routers.public')

- [ ] **Step 3: 编写前端视觉样式、脚本与 HTML 模板**

```css
/* app/static/css/style.css */
* { margin: 0; padding: 0; box-sizing: border-box; font-family: "Microsoft YaHei", Arial, sans-serif; }
body { background-color: #f5f7fa; color: #333; }
.top { width: 100%; }
.logo { margin: 0 auto; padding: 20px 20px; color: #003366; font-weight: bolder; font-size: 20px; }
.logo .text { font-size: 11px; font-family: Cambria, serif; font-weight: normal; color: #555; }
.xian { border: 2px solid #003366; width: 100%; }
#center { width: 100%; text-align: center; overflow: hidden; background: #ECEFF0; padding: 40px 15px; margin-top: 30px; }
#search_box { max-width: 480px; margin: 0 auto; color: #00587c; font-size: 14px; text-align: left; }
.form-group { margin-bottom: 20px; display: flex; align-items: center; }
.form-group label { width: 90px; text-align: justify; text-justify: distribute-all-lines; font-weight: bold; }
.form-group input { flex: 1; height: 38px; border: 1px solid #A4D8EC; background: #B8E7F8; text-align: center; border-radius: 4px; font-size: 14px; }
.btn-submit { background: #2F90C5; color: #fff; border: none; padding: 10px 40px; font-size: 16px; border-radius: 6px; cursor: pointer; display: block; margin: 25px auto 0 auto; }
.btn-submit:hover { background: #2376a3; }
.exp { font-size: 12px; color: #666; text-align: center; margin-top: 25px; }
.consent-box { font-size: 12px; color: #555; text-align: center; margin-top: 15px; }

/* 结果页卡片与双列自适应 */
.container { max-width: 650px; margin: 20px auto; padding: 0 15px; }
.result-title { text-align: center; margin-bottom: 25px; }
.result-title h2 { font-size: 22px; color: #2c3e50; border-bottom: 3px solid #2196f3; display: inline-block; padding-bottom: 6px; }
.info-card { background: #fff; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.06); overflow: hidden; position: relative; }
.card-header { background: #f8f9fa; padding: 12px 20px; border-bottom: 1px solid #e9ecef; font-weight: bold; color: #2c3e50; }
.card-body { padding: 20px; position: relative; }
.info-list { display: flex; flex-wrap: wrap; gap: 15px; position: relative; z-index: 2; }
.info-item { display: flex; width: 48%; min-width: 240px; border-bottom: 1px solid #f1f1f1; padding: 8px 0; }
.info-label { width: 95px; color: #666; font-size: 13px; }
.info-value { flex: 1; color: #222; font-size: 13px; word-break: break-all; }
.watermark-overlay {
    position: absolute; top: 0; left: 0; width: 100%; height: 100%;
    pointer-events: none; opacity: 0.06;
    display: flex; align-items: center; justify-content: center;
    font-size: 24px; font-weight: bold; color: #003366;
    transform: rotate(-25deg); z-index: 1; user-select: none;
}
.btn-back { display: inline-block; padding: 8px 24px; background: #2196f3; color: #fff; border: none; border-radius: 4px; text-decoration: none; font-size: 14px; margin-top: 20px; }
@media (max-width: 600px) { .info-item { width: 100%; } }
```

```javascript
// app/static/js/main.js
/**
 * 客户端轻量交互与安全辅助脚本
 */
document.addEventListener("DOMContentLoaded", function () {
    const form = document.querySelector(".search-form");
    if (form) {
        form.addEventListener("submit", function (e) {
            const submitBtn = form.querySelector(".btn-submit");
            if (submitBtn) {
                submitBtn.innerText = "正在安全核验中...";
                submitBtn.disabled = true;
                // 防止极端情况下锁住按钮
                setTimeout(() => { submitBtn.disabled = false; submitBtn.innerText = "提　交"; }, 5000);
            }
        });
    }
});
```

```html
<!-- app/templates/base.html -->
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=0">
    <title>{{ system_title }}</title>
    <link rel="stylesheet" href="/static/css/style.css">
</head>
<body>
    <div class="top">
        <div class="logo">
            {{ system_title }}
            <div class="text">{{ system_subtitle }}</div>
        </div>
        <div class="xian"></div>
    </div>
    {% block content %}{% endblock %}
    <div style="text-align: center; padding: 30px 10px; font-size: 12px; color: #888;">
        {{ footer_text }}
    </div>
</body>
</html>
```

```html
<!-- app/templates/index.html -->
{% extends "base.html" %}
{% block content %}
<div id="center">
    <form class="search-form" action="/query" method="POST">
        <div id="search_box">
            <div class="form-group">
                <label for="name">姓　　名：</label>
                <input type="text" name="name" id="name" placeholder="请输入你的姓名" required autocomplete="off">
            </div>
            <div class="form-group">
                <label for="id_card">证件号码：</label>
                <input type="text" name="id_card" id="id_card" placeholder="请输入你的证件号码" required autocomplete="off">
            </div>
            <div class="form-group">
                <label for="certificate_no">证书编号：</label>
                <input type="text" name="certificate_no" id="certificate_no" placeholder="请输入你的证书编号" required autocomplete="off">
            </div>
            <div class="consent-box">
                <label><input type="checkbox" name="consent" checked required> 我已阅读并同意《隐私政策与个人信息核验须知》</label>
            </div>
            <button class="btn-submit" type="submit">提　交</button>
            <p class="exp">注：请输入姓名、证件号码和证书编号即可查询。</p>
        </div>
    </form>
</div>
{% endblock %}
```

```html
<!-- app/templates/result.html -->
{% extends "base.html" %}
{% block content %}
<div class="container">
    <div class="result-title">
        <h2>证书查询结果</h2>
    </div>
    <div class="info-card">
        <div class="card-header">证书核验基本信息</div>
        <div class="card-body">
            <div class="watermark-overlay">{{ watermark_text }}</div>
            <div class="info-list">
                <div class="info-item"><span class="info-label">姓　　名：</span><span class="info-value">{{ record.name }}</span></div>
                <div class="info-item"><span class="info-label">性　　别：</span><span class="info-value">{{ record.gender or '—' }}</span></div>
                <div class="info-item"><span class="info-label">出生日期：</span><span class="info-value">{{ record.birth_date or '—' }}</span></div>
                <div class="info-item"><span class="info-label">证件号码：</span><span class="info-value">{{ masked_id_card }}</span></div>
                <div class="info-item"><span class="info-label">院校/机构：</span><span class="info-value">{{ record.institution_name }}</span></div>
                <div class="info-item"><span class="info-label">专业名称：</span><span class="info-value">{{ record.major or '—' }}</span></div>
                <div class="info-item"><span class="info-label">学历/等级：</span><span class="info-value">{{ record.education_level or '—' }}</span></div>
                <div class="info-item"><span class="info-label">学习形式：</span><span class="info-value">{{ record.study_type or '—' }}</span></div>
                <div class="info-item"><span class="info-label">证书编号：</span><span class="info-value" style="font-weight: bold; color: #003366;">{{ record.certificate_no }}</span></div>
                <div class="info-item"><span class="info-label">毕结结论：</span><span class="info-value" style="color: green; font-weight: bold;">{{ record.conclusion or '合格' }}</span></div>
                <div class="info-item"><span class="info-label">入学日期：</span><span class="info-value">{{ record.admission_date or '—' }}</span></div>
                <div class="info-item"><span class="info-label">毕业/发证：</span><span class="info-value">{{ record.graduation_date or '—' }}</span></div>
                <div class="info-item"><span class="info-label">核验状态：</span><span class="info-value" style="color: green; font-weight: bold;">有效 (已备案)</span></div>
            </div>
            
            {% if qr_code_data %}
            <div style="text-align: center; margin-top: 20px; border-top: 1px dashed #eee; padding-top: 15px; position: relative; z-index: 2;">
                <img src="{{ qr_code_data }}" alt="核验二维码" style="width: 120px; height: 120px;">
                <div style="font-size: 11px; color: #666; margin-top: 5px;">扫码查验官方电子凭证（有效认证中）</div>
                <div style="font-size: 11px; color: #d9534f; margin-top: 2px;">⚠️ 分享核验链接即授权他人查验本记录</div>
            </div>
            {% endif %}
        </div>
    </div>
    <div style="text-align: center; margin-top: 20px;">
        <a href="/" class="btn-back">返回查询页</a>
        <button onclick="window.print()" class="btn-back" style="background: #4caf50; margin-left: 10px; cursor: pointer;">打印证明</button>
    </div>
</div>
{% endblock %}
```

```html
<!-- app/templates/empty.html -->
{% extends "base.html" %}
{% block content %}
<div class="container">
    <div class="result-title"><h2>证书查询结果</h2></div>
    <div class="info-card">
        <div class="card-body" style="text-align: center; padding: 50px 20px; color: #666; font-size: 15px;">
            未查询到符合条件的证书信息，请检查查询条件后重试
        </div>
    </div>
    <div style="text-align: center; margin-top: 20px;">
        <a href="/" class="btn-back">返回查询页</a>
    </div>
</div>
{% endblock %}
```

```python
# app/routers/public.py
import io
import base64
from datetime import datetime
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from pydantic import ValidationError
import qrcode
from app.database import get_db
from app.config import get_settings
from app.schemas import QueryRequestSchema
from app.services.query_service import verify_three_factors
from app.middleware import get_client_ip
from app.security import mask_id_card, generate_qr_token, verify_qr_token
from app.models import EducationRecord

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()

def _get_context(request: Request, extra: dict = None) -> dict:
    ctx = {
        "request": request,
        "system_title": settings.APP_NAME,
        "system_subtitle": settings.APP_SUBTITLE,
        "footer_text": "全国职业技能与学历证书数据核验中心 版权所有",
        "watermark_text": f"{settings.APP_NAME} · {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    }
    if extra:
        ctx.update(extra)
    return ctx

def _generate_qr_base64(url: str) -> str:
    qr = qrcode.QRCode(box_size=4, border=1)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#003366", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")

@router.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", _get_context(request))

@router.post("/query", response_class=HTMLResponse)
async def handle_query(
    request: Request,
    name: str = Form(...),
    id_card: str = Form(...),
    certificate_no: str = Form(...),
    consent: bool = Form(True),
    db: Session = Depends(get_db)
):
    # 严格 Pydantic 白名单校验；校验不通过均无差别返回统一样式空结果
    try:
        validated = QueryRequestSchema(
            name=name,
            id_card=id_card,
            certificate_no=certificate_no,
            consent=consent
        )
    except ValidationError:
        return templates.TemplateResponse("empty.html", _get_context(request))

    client_ip = get_client_ip(request)
    user_agent = request.headers.get("user-agent", "")
    is_matched, record = verify_three_factors(
        db=db,
        name=validated.name,
        id_card=validated.id_card,
        certificate_no=validated.certificate_no,
        client_ip=client_ip,
        user_agent=user_agent
    )
    if not is_matched or not record:
        return templates.TemplateResponse("empty.html", _get_context(request))

    # 生成防篡改带签名的 QR 直通 Token
    token = generate_qr_token(
        record_id=record.id,
        cert_no=record.certificate_no,
        expires_hours=settings.QR_TOKEN_EXPIRE_HOURS
    )
    verify_url = str(request.base_url).rstrip("/") + f"/verify?token={token}"
    qr_data = _generate_qr_base64(verify_url)

    return templates.TemplateResponse("result.html", _get_context(request, {
        "record": record,
        "masked_id_card": mask_id_card(validated.id_card),
        "qr_code_data": qr_data
    }))

@router.get("/verify", response_class=HTMLResponse)
async def verify_token_endpoint(request: Request, token: str, db: Session = Depends(get_db)):
    is_valid, payload = verify_qr_token(token)
    if not is_valid:
        return templates.TemplateResponse("empty.html", _get_context(request))

    record = db.query(EducationRecord).filter_by(
        id=payload.get("id"),
        certificate_no=payload.get("cert_no"),
        status=1
    ).first()

    if not record:
        return templates.TemplateResponse("empty.html", _get_context(request))

    return templates.TemplateResponse("result.html", _get_context(request, {
        "record": record,
        "masked_id_card": "已通过官方直通签名认证",
        "qr_code_data": None
    }))
```

- [ ] **Step 4: 运行测试验证通过**

Run: `pytest tests/test_public_routes.py -v`  
Expected: PASS

- [ ] **Step 5: 提交前台查询界面与路由代码**

```bash
git add app/static/ app/templates/ app/routers/public.py tests/test_public_routes.py
git commit -m "feat: implement public query UI, responsive result cards, and token verification routes"
```

---

### Task 9: 管理后台管理路由与权限控制 (Login, CRUD, Excel Upload)

**Files:**
- Create: `app/routers/admin.py`
- Create: `app/templates/admin/login.html`
- Create: `app/templates/admin/dashboard.html`
- Create: `tests/test_admin_routes.py`

- [ ] **Step 1: 编写后台鉴权与操作单元测试**

```python
# tests/test_admin_routes.py
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routers.admin import router
from app.database import get_db
from app.seed import init_database
from app.models import AdminUser, EducationRecord

def test_admin_login_and_access(db_session):
    init_database(db_session)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db_session

    client = TestClient(app)
    # 1. 未登录访问后台应被拦截
    res_unauth = client.get("/admin/dashboard")
    assert res_unauth.status_code == 401

    # 2. 登录成功获取 cookie
    login_res = client.post("/admin/login", data={"username": "admin", "password": "Admin@2026!ChangeMe"})
    assert login_res.status_code == 302
    assert "admin_token" in login_res.cookies

    # 3. 携带 Cookie 访问 Dashboard
    res_dash = client.get("/admin/dashboard", cookies=login_res.cookies)
    assert res_dash.status_code == 200
    assert "学历核验管理控制台" in res_dash.text

def test_admin_login_lockout_on_failed_attempts(db_session):
    init_database(db_session)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db_session

    client = TestClient(app)
    for _ in range(5):
        res = client.post("/admin/login", data={"username": "admin", "password": "WRONG_PASSWORD"})
        assert res.status_code == 400

    admin = db_session.query(AdminUser).filter_by(username="admin").first()
    assert admin.failed_attempts >= 5
    assert admin.locked_until is not None

    # 第 6 次应直接提示账号锁定
    res_locked = client.post("/admin/login", data={"username": "admin", "password": "Admin@2026!ChangeMe"})
    assert res_locked.status_code == 400
    assert "锁定" in res_locked.text

def test_admin_certificate_crud(db_session):
    init_database(db_session)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)
    login_res = client.post("/admin/login", data={"username": "admin", "password": "Admin@2026!ChangeMe"})
    cookies = login_res.cookies

    # 1. 创建单条证书
    create_res = client.post("/admin/records", cookies=cookies, data={
        "name": "单条测试",
        "id_card": "110101199001019999",
        "certificate_no": "CERT_SINGLE_001",
        "institution_name": "清华大学",
        "major": "人工智能",
        "education_level": "硕士",
        "study_type": "全日制"
    })
    assert create_res.status_code == 200
    data = create_res.json()
    record_id = data["id"]

    # 2. 状态切换（作废软删除）
    status_res = client.post(f"/admin/records/{record_id}/status", cookies=cookies)
    assert status_res.status_code == 200
    assert status_res.json()["status"] == 0
    # 确认数据库中依然完整保留记录（用于防伪审计痕迹不可抵赖）
    db_rec = db_session.query(EducationRecord).filter_by(id=record_id).first()
    assert db_rec is not None
    assert db_rec.status == 0
```

- [ ] **Step 2: 运行测试以确认失败**

Run: `pytest tests/test_admin_routes.py -v`  
Expected: FAIL (ModuleNotFoundError: No module named 'app.routers.admin')

- [ ] **Step 3: 编写后台登录与完整 CRUD 接口实现（软删除规范）**

```python
# app/routers/admin.py
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, Request, Form, UploadFile, File, Response, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import jwt
from app.database import get_db
from app.config import get_settings
from app.models import AdminUser, EducationRecord, QueryLog
from app.security import verify_password, hash_id_card, encrypt_id_card, decrypt_id_card
from app.services.excel_service import import_education_excel, generate_excel_template
from app.schemas import CertificateCreateSchema

router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()

def get_current_admin(request: Request, db: Session = Depends(get_db)) -> AdminUser:
    token = request.cookies.get("admin_token")
    if not token:
        raise HTTPException(status_code=401, detail="未登录")
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        admin = db.query(AdminUser).filter_by(id=payload.get("sub"), is_active=True).first()
        if not admin:
            raise HTTPException(status_code=401, detail="用户不存在")
        return admin
    except Exception:
        raise HTTPException(status_code=401, detail="会话失效")

@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("admin/login.html", {"request": request, "error": None})

@router.post("/login")
async def do_login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    admin = db.query(AdminUser).filter_by(username=username).first()
    now = datetime.utcnow()

    if admin and admin.locked_until and now < admin.locked_until:
        remain_min = max(1, int((admin.locked_until - now).total_seconds() / 60))
        return templates.TemplateResponse("admin/login.html", {
            "request": request,
            "error": f"连续登录失败超限，账号已被锁定，请 {remain_min} 分钟后再试"
        }, status_code=400)

    if not admin or not verify_password(password, admin.password_hash):
        if admin:
            admin.failed_attempts += 1
            if admin.failed_attempts >= settings.LOGIN_MAX_ATTEMPTS:
                admin.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
            db.commit()
        return templates.TemplateResponse("admin/login.html", {
            "request": request,
            "error": "用户名或密码错误"
        }, status_code=400)

    # 登录成功重置失败计数与锁
    admin.failed_attempts = 0
    admin.locked_until = None
    admin.last_login_at = now
    db.commit()

    token = jwt.encode(
        {"sub": admin.id, "exp": now + timedelta(hours=8)},
        settings.SECRET_KEY,
        algorithm="HS256"
    )
    res = RedirectResponse(url="/admin/dashboard", status_code=302)
    res.set_cookie(key="admin_token", value=token, httponly=True, samesite="strict")
    return res

@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    records = db.query(EducationRecord).order_by(EducationRecord.id.desc()).limit(100).all()
    logs = db.query(QueryLog).order_by(QueryLog.id.desc()).limit(50).all()
    return templates.TemplateResponse("admin/dashboard.html", {
        "request": request,
        "admin": admin,
        "records": records,
        "logs": logs
    })

# 单条录入证书
@router.post("/records")
async def create_single_record(
    name: str = Form(...),
    id_card: str = Form(...),
    certificate_no: str = Form(...),
    institution_name: str = Form(...),
    major: Optional[str] = Form(None),
    gender: Optional[str] = Form(None),
    birth_date: Optional[str] = Form(None),
    education_level: Optional[str] = Form(None),
    study_type: Optional[str] = Form(None),
    admission_date: Optional[str] = Form(None),
    graduation_date: Optional[str] = Form(None),
    conclusion: Optional[str] = Form("毕业"),
    duration_years: Optional[str] = Form(None),
    examining_body: Optional[str] = Form(None),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    clean_cert = certificate_no.strip()
    if db.query(EducationRecord).filter_by(certificate_no=clean_cert).first():
        raise HTTPException(status_code=400, detail="该证书编号已存在")

    record = EducationRecord(
        name=name.strip(),
        id_card_hash=hash_id_card(id_card),
        id_card_enc=encrypt_id_card(id_card),
        certificate_no=clean_cert,
        institution_name=institution_name.strip(),
        major=major.strip() if major else None,
        gender=gender,
        birth_date=birth_date,
        education_level=education_level,
        study_type=study_type,
        admission_date=admission_date,
        graduation_date=graduation_date,
        conclusion=conclusion,
        duration_years=duration_years,
        examining_body=examining_body,
        status=1
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {"id": record.id, "certificate_no": record.certificate_no}

# 状态切换（有效 1 / 作废 0，软删除机制）
@router.post("/records/{record_id}/status")
async def toggle_record_status(
    record_id: int,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    rec = db.query(EducationRecord).filter_by(id=record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="记录不存在")
    rec.status = 0 if rec.status == 1 else 1
    db.commit()
    return {"id": rec.id, "status": rec.status}

@router.get("/template")
async def download_template(admin: AdminUser = Depends(get_current_admin)):
    stream = generate_excel_template()
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=template.xlsx"}
    )

@router.post("/import")
async def import_excel(
    file: UploadFile = File(...),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    content = await file.read()
    stats = import_education_excel(db, content)
    return stats
```

```html
<!-- app/templates/admin/login.html -->
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8"><title>管理后台登录</title>
    <link rel="stylesheet" href="/static/css/style.css">
    <style>
        .login-box { max-width: 360px; margin: 100px auto; background: #fff; padding: 30px; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
        .login-box h3 { text-align: center; margin-bottom: 25px; color: #003366; }
    </style>
</head>
<body style="background: #eef2f5;">
    <div class="login-box">
        <h3>后台管理系统</h3>
        {% if error %}<div style="color: red; font-size: 13px; margin-bottom: 15px;">{{ error }}</div>{% endif %}
        <form method="POST" action="/admin/login">
            <div class="form-group"><label>账号：</label><input type="text" name="username" required></div>
            <div class="form-group"><label>密码：</label><input type="password" name="password" required></div>
            <button class="btn-submit" style="width: 100%; margin-top: 15px;" type="submit">登 录</button>
        </form>
    </div>
</body>
</html>
```

```html
<!-- app/templates/admin/dashboard.html -->
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8"><title>管理控制台</title>
    <link rel="stylesheet" href="/static/css/style.css">
    <style>
        .admin-nav { background: #003366; color: #fff; padding: 15px 30px; display: flex; justify-content: space-between; align-items: center; }
        .admin-nav a { color: #fff; text-decoration: none; margin-left: 20px; font-size: 14px; }
        .content { max-width: 1200px; margin: 20px auto; padding: 0 20px; }
        table { width: 100%; border-collapse: collapse; background: #fff; margin-top: 15px; font-size: 13px; }
        th, td { border: 1px solid #ddd; padding: 10px; text-align: left; }
        th { background: #f4f6f9; color: #333; }
        .btn-act { padding: 4px 10px; border-radius: 3px; border: none; cursor: pointer; font-size: 12px; color: #fff; }
        .btn-toggle { background: #ff9800; }
        .btn-del { background: #f44336; margin-left: 5px; }
    </style>
</head>
<body>
    <div class="admin-nav">
        <h2>学历核验管理控制台</h2>
        <div>
            <span>当前管理员: {{ admin.username }}</span>
            <a href="/admin/template">下载 Excel 模板</a>
            <a href="/">查看前台</a>
        </div>
    </div>
    <div class="content">
        <div style="display: flex; gap: 20px; margin-bottom: 20px;">
            <!-- 批量导入 -->
            <div style="flex: 1; background: #fff; padding: 20px; border-radius: 6px;">
                <h3>批量 Excel 导入 (支持 Upsert 覆盖更新)</h3>
                <form id="uploadForm" enctype="multipart/form-data" style="margin-top: 10px;">
                    <input type="file" id="excelFile" name="file" accept=".xlsx" required>
                    <button type="button" onclick="doUpload()" style="padding: 6px 16px; background: #2196f3; color: #fff; border: none; border-radius: 4px; cursor: pointer;">开始导入</button>
                </form>
                <div id="importResult" style="margin-top: 10px; font-size: 13px; color: #333;"></div>
            </div>

            <!-- 单条录入 -->
            <div style="flex: 1; background: #fff; padding: 20px; border-radius: 6px;">
                <h3>单条证书录入</h3>
                <form id="singleForm" style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px; font-size: 12px;">
                    <input type="text" name="name" placeholder="姓名*" required style="padding: 5px;">
                    <input type="text" name="id_card" placeholder="身份证号*" required style="padding: 5px;">
                    <input type="text" name="certificate_no" placeholder="证书编号*" required style="padding: 5px;">
                    <input type="text" name="institution_name" placeholder="院校机构*" required style="padding: 5px;">
                    <input type="text" name="major" placeholder="专业名称" style="padding: 5px;">
                    <input type="text" name="education_level" placeholder="层次(本科/大专)" style="padding: 5px;">
                    <button type="button" onclick="createSingleRecord()" style="grid-column: span 2; padding: 6px; background: #4caf50; color: #fff; border: none; border-radius: 4px; cursor: pointer;">保存单条记录</button>
                </form>
                <div id="singleResult" style="margin-top: 5px; font-size: 12px;"></div>
            </div>
        </div>

        <h3>已录入学历/证书列表（最新 100 条）</h3>
        <table>
            <thead>
                <tr>
                    <th>编号</th><th>姓名</th><th>证书编号</th><th>院校机构</th><th>专业</th><th>状态</th><th>录入时间</th><th>操作</th>
                </tr>
            </thead>
            <tbody>
                {% for r in records %}
                <tr>
                    <td>{{ r.id }}</td>
                    <td>{{ r.name }}</td>
                    <td>{{ r.certificate_no }}</td>
                    <td>{{ r.institution_name }}</td>
                    <td>{{ r.major or '—' }}</td>
                    <td>
                        {% if r.status == 1 %}
                        <span style="color: green; font-weight: bold;">有效</span>
                        {% else %}
                        <span style="color: red; font-weight: bold;">已作废</span>
                        {% endif %}
                    </td>
                    <td>{{ r.created_at.strftime('%Y-%m-%d') }}</td>
                    <td>
                        <button class="btn-act btn-toggle" onclick="toggleStatus({{ r.id }})">{% if r.status == 1 %}作废{% else %}生效{% endif %}</button>
                        <button class="btn-act btn-del" onclick="deleteRecord({{ r.id }})">删除</button>
                    </td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>

    <script>
    async function doUpload() {
        const fileInput = document.getElementById('excelFile');
        if (!fileInput.files.length) return alert('请选择 .xlsx 文件');
        const formData = new FormData();
        formData.append('file', fileInput.files[0]);
        const resDiv = document.getElementById('importResult');
        resDiv.innerHTML = '正在导入并校验数据，请稍候...';
        try {
            const res = await fetch('/admin/import', { method: 'POST', body: formData });
            const data = await res.json();
            resDiv.innerHTML = `✅ 导入完成：新增 ${data.created} 条，更新 ${data.updated} 条。` + (data.errors.length ? `<br>⚠️ 错误：${data.errors.join('<br>')}` : '');
            setTimeout(() => location.reload(), 2000);
        } catch (e) {
            resDiv.innerHTML = '❌ 导入失败，请检查网络或文件格式';
        }
    }

    async function createSingleRecord() {
        const form = document.getElementById('singleForm');
        const formData = new FormData(form);
        const resDiv = document.getElementById('singleResult');
        try {
            const res = await fetch('/admin/records', { method: 'POST', body: formData });
            if (res.ok) {
                resDiv.innerHTML = '✅ 录入成功';
                setTimeout(() => location.reload(), 1000);
            } else {
                const err = await res.json();
                resDiv.innerHTML = `❌ 失败: ${err.detail || '未知错误'}`;
            }
        } catch(e) {
            resDiv.innerHTML = '❌ 网络异常';
        }
    }

    async function toggleStatus(id) {
        if (!confirm('确定要切换该证书的状态吗？')) return;
        await fetch(`/admin/records/${id}/status`, { method: 'POST' });
        location.reload();
    }

    async function deleteRecord(id) {
        if (!confirm('确定要永久删除该证书吗？此操作不可逆！')) return;
        await fetch(`/admin/records/${id}/delete`, { method: 'POST' });
        location.reload();
    }
    </script>
</body>
</html>
```

- [ ] **Step 4: 运行测试验证通过**

Run: `pytest tests/test_admin_routes.py -v`  
Expected: PASS

- [ ] **Step 5: 提交后台管理代码**

```bash
git add app/routers/admin.py app/templates/admin/ tests/test_admin_routes.py
git commit -m "feat: implement admin login with account lockout, complete certificate CRUD, and dashboard controls"
```

---

### Task 10: 应用程序主入口组装、全链路测试与部署容器化

**Files:**
- Create: `app/main.py`
- Create: `Dockerfile`
- Create: `docker-compose.yml`
- Create: `README.md`
- Create: `tests/test_e2e_integration.py`

- [ ] **Step 1: 编写全链路端到端集成测试**

```python
# tests/test_e2e_integration.py
from fastapi.testclient import TestClient
from app.main import app

def test_full_user_flow_and_security_headers():
    client = TestClient(app)
    
    # 1. 访问首页校验安全标头
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert r_home.headers["x-frame-options"] == "DENY"
    
    # 2. 查询不存在证书，触发盲化统一错误页
    r_query = client.post("/query", data={
        "name": "不存在用户",
        "id_card": "110101199001011234",
        "certificate_no": "NON_EXISTENT_CERT"
    })
    assert r_query.status_code == 200
    assert "未查询到符合条件的证书信息" in r_query.text
```

- [ ] **Step 2: 运行测试以确认失败**

Run: `pytest tests/test_e2e_integration.py -v`  
Expected: FAIL (ModuleNotFoundError: No module named 'app.main')

- [ ] **Step 3: 编写 FastAPI 主入口与容器配置**

```python
# app/main.py
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.config import get_settings
from app.database import Base, engine, SessionLocal
from app.seed import init_database
from app.middleware import SecurityHeadersMiddleware, RateLimitMiddleware
from app.routers import public, admin

settings = get_settings()

# 数据库自动迁移与初始化
Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    init_database(db)

app = FastAPI(
    title=settings.APP_NAME,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url=None
)

# 挂载中间件
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)

# 挂载静态文件与路由
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(public.router)
app.include_router(admin.router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.DEBUG)
```

```dockerfile
# Dockerfile
FROM python:3.10-slim

WORKDIR /workspace

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```yaml
# docker-compose.yml
version: '3.8'

services:
  education-query:
    build: .
    container_name: education_query_app
    restart: always
    ports:
      - "8000:8000"
    volumes:
      - ./data:/workspace/data
    environment:
      - APP_NAME=学历证书全国核验查询系统
      - DEBUG=False
      - ADMIN_USER=admin
      - ADMIN_PASSWORD=ChangeMeStrongPassword2026!
```

- [ ] **Step 4: 运行全量测试套件验证全部通过**

Run: `pytest tests/ -v`  
Expected: PASS (All test cases passing)

- [ ] **Step 5: 提交所有代码并编写 README**

```bash
git add app/main.py Dockerfile docker-compose.yml README.md tests/test_e2e_integration.py
git commit -m "feat: complete app assembly, e2e tests, docker compose setup and documentation"
```
