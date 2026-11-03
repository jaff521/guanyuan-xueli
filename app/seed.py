import os
from sqlalchemy.orm import Session
from app.models import AdminUser, SystemConfig
from app.security import get_password_hash
from app.config import get_settings, DEFAULT_ADMIN_PASSWORD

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
    admin_pass = os.getenv("ADMIN_PASSWORD", DEFAULT_ADMIN_PASSWORD)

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
