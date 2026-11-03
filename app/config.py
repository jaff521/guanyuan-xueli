import os
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="allow")

    APP_NAME: str = "学历证书全国核验查询系统"
    APP_SUBTITLE: str = "National Inquiry System for Certificates"
    DEBUG: bool = False
    
    # 数据库配置
    DATABASE_URL: str = "sqlite:///./data/education.db"
    
    # 安全密钥（生产环境必须通过环境变量注入；以下仅为开发/测试兜底默认值，生产启动会被 validate_production_settings 拦截）
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-insecure-secret-key-change-in-production")
    HMAC_SECRET_KEY: str = os.getenv("HMAC_SECRET_KEY", "dev-insecure-hmac-pepper-key-change-me-32bytes")
    AES_SECRET_KEY: str = os.getenv("AES_SECRET_KEY", "dev-insecure-aes-gcm-key-change-me-32bytes")
    
    # 限流与安全
    RATE_LIMIT_PER_MINUTE: int = 20
    LOGIN_MAX_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 30
    
    # 凭证生命周期
    QR_TOKEN_EXPIRE_HOURS: int = 24
    QUERY_LOG_RETENTION_DAYS: int = 180
    
    # 真实 IP 信任代理（默认仅信任回环地址）
    TRUSTED_PROXIES: List[str] = ["127.0.0.1", "::1"]

@lru_cache()
def get_settings() -> Settings:
    return Settings()

# 默认初始管理员密码（仅用于首次 Seed；生产环境必须覆盖）
DEFAULT_ADMIN_PASSWORD = "Admin@2026!ChangeMe"

# 开发/测试兜底密钥哨兵值，生产环境一旦命中即拒绝启动
INSECURE_SECRET_DEFAULTS = {
    "dev-insecure-secret-key-change-in-production",
    "dev-insecure-hmac-pepper-key-change-me-32bytes",
    "dev-insecure-aes-gcm-key-change-me-32bytes",
}

def validate_production_settings() -> None:
    """生产启动前校验：密钥/管理员密码未安全注入时拒绝启动，防止默认弱密钥裸奔。"""
    s = get_settings()
    if s.DEBUG:
        return
    problems = []
    for name in ("SECRET_KEY", "HMAC_SECRET_KEY", "AES_SECRET_KEY"):
        val = getattr(s, name)
        if val in INSECURE_SECRET_DEFAULTS or len(val) < 16:
            problems.append(name)
    admin_pass = os.getenv("ADMIN_PASSWORD", "")
    if not admin_pass or admin_pass == DEFAULT_ADMIN_PASSWORD:
        problems.append("ADMIN_PASSWORD")
    if problems:
        raise RuntimeError(
            "生产环境启动校验失败：以下项未通过环境变量安全注入或仍为默认值 —— "
            + ", ".join(problems)
            + "。请设置后重试（SECRET_KEY/HMAC_SECRET_KEY/AES_SECRET_KEY 长度 ≥ 16，ADMIN_PASSWORD 使用强密码）。"
        )
