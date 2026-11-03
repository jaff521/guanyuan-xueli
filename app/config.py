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
    TRUSTED_PROXIES: List[str] = ["127.0.0.1", "::1"]

@lru_cache()
def get_settings() -> Settings:
    return Settings()
