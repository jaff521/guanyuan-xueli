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

def test_init_database_idempotent(db_session):
    # 验证多次执行不重复插入
    init_database(db_session)
    count_admin = db_session.query(AdminUser).count()
    count_config = db_session.query(SystemConfig).count()

    init_database(db_session)
    assert db_session.query(AdminUser).count() == count_admin
    assert db_session.query(SystemConfig).count() == count_config
