from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routers.admin import router
from app.database import get_db
from app.seed import init_database
from app.models import AdminUser, EducationRecord
from tests.helpers import login_admin

def test_admin_login_and_access(db_session):
    init_database(db_session)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db_session

    client = TestClient(app)
    # 1. 未登录访问后台应被拦截 401
    res_unauth = client.get("/admin/dashboard")
    assert res_unauth.status_code == 401

    # 2. 登录成功获取 cookie (不自动跟随后续重定向，校验 302 及 Set-Cookie)
    login_res = login_admin(client, "Admin@2026!ChangeMe")
    assert login_res.status_code == 302
    assert "admin_token" in login_res.cookies

    # 3. 携带 Cookie 访问 Dashboard
    client.cookies.set("admin_token", login_res.cookies["admin_token"])
    res_dash = client.get("/admin/dashboard")
    assert res_dash.status_code == 200
    assert "学历核验管理控制台" in res_dash.text

def test_admin_login_lockout_on_failed_attempts(db_session):
    init_database(db_session)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db_session

    client = TestClient(app)
    for _ in range(5):
        res = login_admin(client, "WRONG_PASSWORD")
        assert res.status_code == 400

    admin = db_session.query(AdminUser).filter_by(username="admin").first()
    assert admin.failed_attempts >= 5
    assert admin.locked_until is not None

    # 第 6 次应直接提示账号锁定
    res_locked = login_admin(client, "Admin@2026!ChangeMe")
    assert res_locked.status_code == 400
    assert "锁定" in res_locked.text

def test_admin_login_requires_csrf_token(db_session):
    """登录前置 CSRF：不带 login_csrf_token 的跨站 POST 必须 403，且不消耗失败计数。"""
    init_database(db_session)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)

    # 先领 cookie，再模拟跨站表单：只提交 cookie 不带表单 token
    client.get("/admin/login")
    res_cross_site = client.post("/admin/login", data={
        "username": "admin", "password": "Admin@2026!ChangeMe"
    }, follow_redirects=False)
    assert res_cross_site.status_code == 403
    assert "admin_token" not in res_cross_site.cookies

    # 伪造 token（cookie 与表单不一致）同样 403
    res_forged = client.post("/admin/login", data={
        "username": "admin", "password": "Admin@2026!ChangeMe", "login_csrf_token": "forged_evil"
    }, follow_redirects=False)
    assert res_forged.status_code == 403

    admin = db_session.query(AdminUser).filter_by(username="admin").first()
    assert admin.failed_attempts == 0

    # 正常双重提交仍可登录
    assert login_admin(client, "Admin@2026!ChangeMe").status_code == 302

def test_admin_certificate_crud(db_session):
    init_database(db_session)
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)
    login_res = login_admin(client, "Admin@2026!ChangeMe")
    client.cookies.set("admin_token", login_res.cookies["admin_token"])
    client.cookies.set("csrf_token", login_res.cookies["csrf_token"])
    csrf_headers = {"X-CSRF-Token": login_res.cookies["csrf_token"]}

    # 1. 创建单条证书
    create_res = client.post("/admin/records", data={
        "name": "单条测试",
        "id_card": "110101199001019999",
        "certificate_no": "CERT_SINGLE_001",
        "institution_name": "清华大学",
        "major": "人工智能",
        "education_level": "硕士",
        "study_type": "全日制"
    }, headers=csrf_headers)
    assert create_res.status_code == 200
    data = create_res.json()
    record_id = data["id"]

    # 2. 状态切换（作废软删除 status=0）
    status_res = client.post(f"/admin/records/{record_id}/status", headers=csrf_headers)
    assert status_res.status_code == 200
    assert status_res.json()["status"] == 0
    # 确认数据库中依然完整保留记录（用于防伪审计痕迹不可抵赖）
    db_rec = db_session.query(EducationRecord).filter_by(id=record_id).first()
    assert db_rec is not None
    assert db_rec.status == 0

    # 再次切换生效 (status=1)
    status_res2 = client.post(f"/admin/records/{record_id}/status", headers=csrf_headers)
    assert status_res2.status_code == 200
    assert status_res2.json()["status"] == 1
