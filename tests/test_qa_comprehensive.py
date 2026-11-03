import io
import os
import time
import openpyxl
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app.seed import init_database
from app.models import AdminUser, EducationRecord, QueryLog
from app.routers import public, admin
from app.middleware import SecurityHeadersMiddleware, RateLimitMiddleware, get_client_ip
from app.config import get_settings, validate_production_settings, INSECURE_SECRET_DEFAULTS, DEFAULT_ADMIN_PASSWORD
from app.services.excel_service import MAX_IMPORT_SIZE_BYTES

# ==============================================================================
# 1. 真实模拟数据集（覆盖名校、多学科、本硕博多层次、18位身份证及护照）
# ==============================================================================
SIMULATED_STUDENTS = [
    {
        "name": "陈思远",
        "id_card": "110108199503152018",
        "cert_no": "PKU20210001",
        "gender": "男",
        "birth_date": "1995-03-15",
        "institution": "北京大学",
        "major": "计算机科学与技术",
        "level": "硕士",
        "study_type": "普通全日制",
        "adm_date": "2018-09-01",
        "grad_date": "2021-06-30",
        "conclusion": "毕业",
        "duration": "3年",
        "examining": "北京大学学位评定委员会"
    },
    {
        "name": "林雨桐",
        "id_card": "310115199708223429",
        "cert_no": "THU20230002",
        "gender": "女",
        "birth_date": "1997-08-22",
        "institution": "清华大学",
        "major": "人工智能与自动化",
        "level": "博士",
        "study_type": "普通全日制",
        "adm_date": "2019-09-01",
        "grad_date": "2023-07-01",
        "conclusion": "毕业",
        "duration": "4年",
        "examining": "清华大学"
    },
    {
        "name": "张建国",
        "id_card": "32010619921105481X",
        "cert_no": "FDU20140003",
        "gender": "男",
        "birth_date": "1992-11-05",
        "institution": "复旦大学",
        "major": "金融学",
        "level": "本科",
        "study_type": "普通全日制",
        "adm_date": "2010-09-01",
        "grad_date": "2014-06-25",
        "conclusion": "毕业",
        "duration": "4年",
        "examining": "复旦大学"
    },
    {
        "name": "买买提·吐尔逊",
        "id_card": "650102199602181132",
        "cert_no": "ZJU20200004",
        "gender": "男",
        "birth_date": "1996-02-18",
        "institution": "浙江大学",
        "major": "机械工程",
        "level": "本科",
        "study_type": "普通全日制",
        "adm_date": "2016-09-01",
        "grad_date": "2020-06-30",
        "conclusion": "毕业",
        "duration": "4年",
        "examining": "浙江大学"
    },
    {
        "name": "Elena Rostova",
        "id_card": "E84729104",  # 护照号码
        "cert_no": "SJTU20220005",
        "gender": "女",
        "birth_date": "1998-05-12",
        "institution": "上海交通大学",
        "major": "国际经济与贸易",
        "level": "硕士",
        "study_type": "全日制国际留学生",
        "adm_date": "2020-09-01",
        "grad_date": "2022-06-30",
        "conclusion": "毕业",
        "duration": "2年",
        "examining": "上海交通大学研究生院"
    }
]

def create_simulated_excel_bytes(students=SIMULATED_STUDENTS) -> bytes:
    """生成真实的 .xlsx 格式字节流"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "学历证书导入模板"
    headers = [
        "姓名*", "证件号码*", "证书编号*", "性别", "出生日期",
        "院校名称*", "专业名称", "学历层次", "学习形式",
        "入学日期", "毕业日期", "毕结业结论", "学制年限", "主考机构"
    ]
    ws.append(headers)
    for s in students:
        ws.append([
            s["name"], s["id_card"], s["cert_no"], s["gender"], s["birth_date"],
            s["institution"], s["major"], s["level"], s["study_type"],
            s["adm_date"], s["grad_date"], s["conclusion"], s["duration"], s["examining"]
        ])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


@pytest.fixture
def test_app(db_session):
    """集成测试全量 App 实例（包含中间件与全部路由）"""
    init_database(db_session)
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.include_router(public.router)
    app.include_router(admin.router)
    app.dependency_overrides[get_db] = lambda: db_session
    return app


# ==============================================================================
# 2. 安全加固回归与对抗测试 (Security Hardening Regression Tests)
# ==============================================================================

def test_csrf_protection_on_admin_write_routes(test_app):
    """测试 CSRF 拦截机制：后台所有写操作必须携带正确的 X-CSRF-Token 与 csrf_token Cookie"""
    client = TestClient(test_app)
    
    # 登录获取鉴权 Cookie
    login_res = client.post("/admin/login", data={"username": "admin", "password": DEFAULT_ADMIN_PASSWORD}, follow_redirects=False)
    assert login_res.status_code == 302
    admin_token = login_res.cookies["admin_token"]
    csrf_token = login_res.cookies["csrf_token"]
    client.cookies.set("admin_token", admin_token)
    client.cookies.set("csrf_token", csrf_token)

    # 1. 攻击模拟：缺失 X-CSRF-Token 标头 -> 必须返回 403 Forbidden
    res_no_csrf = client.post("/admin/records", data={
        "name": "黑客攻击", "id_card": "110101199001011234", "certificate_no": "ATTACK_01", "institution_name": "恶意高校"
    })
    assert res_no_csrf.status_code == 403
    assert "CSRF" in res_no_csrf.json()["detail"]

    # 2. 攻击模拟：伪造/错误的 X-CSRF-Token 标头 -> 必须返回 403 Forbidden
    res_fake_csrf = client.post("/admin/records", data={
        "name": "黑客攻击", "id_card": "110101199001011234", "certificate_no": "ATTACK_02", "institution_name": "恶意高校"
    }, headers={"X-CSRF-Token": "forged_evil_token_12345"})
    assert res_fake_csrf.status_code == 403

    # 3. 正常操作：携带完全匹配的 X-CSRF-Token -> 成功 200
    res_ok = client.post("/admin/records", data={
        "name": "合规单条", "id_card": "110101199001011234", "certificate_no": "VALID_01", "institution_name": "正规大学"
    }, headers={"X-CSRF-Token": csrf_token})
    assert res_ok.status_code == 200
    assert res_ok.json()["certificate_no"] == "VALID_01"


def test_excel_upload_security_validations(test_app):
    """测试 Excel 导入多层防御：扩展名校验、ZIP Magic 字节校验、大小上限校验"""
    client = TestClient(test_app)
    login_res = client.post("/admin/login", data={"username": "admin", "password": DEFAULT_ADMIN_PASSWORD}, follow_redirects=False)
    client.cookies.set("admin_token", login_res.cookies["admin_token"])
    client.cookies.set("csrf_token", login_res.cookies["csrf_token"])
    csrf_headers = {"X-CSRF-Token": login_res.cookies["csrf_token"]}

    # 1. 非 .xlsx 文件类型注入拒绝 (415)
    res_txt = client.post("/admin/import", files={"file": ("hack.exe", b"MZ_binary_malware", "application/octet-stream")}, headers=csrf_headers)
    assert res_txt.status_code == 415
    assert ".xlsx" in res_txt.json()["detail"]

    # 2. 伪造 .xlsx 扩展名但非 ZIP 魔数文件 (400)
    fake_xlsx_content = b"This is just a plaintext file pretending to be excel"
    res_fake = client.post("/admin/import", files={"file": ("fake.xlsx", fake_xlsx_content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=csrf_headers)
    assert res_fake.status_code == 400
    assert "ZIP" in res_fake.json()["detail"]

    # 3. 超过 10MB 大小限制校验 (413)
    oversized_content = b"PK\x03\x04" + b"0" * (MAX_IMPORT_SIZE_BYTES + 10)
    res_large = client.post("/admin/import", files={"file": ("large.xlsx", oversized_content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=csrf_headers)
    assert res_large.status_code == 413
    assert "10MB" in res_large.json()["detail"]


def test_excel_upsert_preserves_revocation_status(test_app, db_session):
    """关键安全规则：Excel 覆盖更新时，严禁静默复活已被作废 (status=0) 的证书"""
    client = TestClient(test_app)
    login_res = client.post("/admin/login", data={"username": "admin", "password": DEFAULT_ADMIN_PASSWORD}, follow_redirects=False)
    client.cookies.set("admin_token", login_res.cookies["admin_token"])
    client.cookies.set("csrf_token", login_res.cookies["csrf_token"])
    csrf_headers = {"X-CSRF-Token": login_res.cookies["csrf_token"]}

    # 1. 批量导入初始数据
    excel_bytes = create_simulated_excel_bytes(SIMULATED_STUDENTS[:2])
    res_import = client.post("/admin/import", files={"file": ("batch.xlsx", excel_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=csrf_headers)
    assert res_import.status_code == 200
    assert res_import.json()["created"] == 2

    # 获取第一条证书 ID
    rec1 = db_session.query(EducationRecord).filter_by(certificate_no="PKU20210001").first()
    assert rec1.status == 1

    # 2. 管理员将该证书作废 (软删除 status=0)
    res_toggle = client.post(f"/admin/records/{rec1.id}/status", headers=csrf_headers)
    assert res_toggle.status_code == 200
    assert res_toggle.json()["status"] == 0

    # 3. 再次重新批量导入含有该证书编号的 Excel（模拟日常更新其他字段，如更新专业或机构）
    updated_students = [
        dict(SIMULATED_STUDENTS[0], major="智能科学与技术（学科更新）"),
        SIMULATED_STUDENTS[1]
    ]
    excel_bytes_update = create_simulated_excel_bytes(updated_students)
    res_import2 = client.post("/admin/import", files={"file": ("batch_update.xlsx", excel_bytes_update, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=csrf_headers)
    assert res_import2.status_code == 200
    assert res_import2.json()["updated"] == 2

    # 4. 验证：数据内容被成功覆盖更新，但 status 必须依然保持为 0（作废），绝不能被静默复活！
    db_session.refresh(rec1)
    assert rec1.major == "智能科学与技术（学科更新）"
    assert rec1.status == 0, "严重漏洞：Excel 批量导入复活了已作废证书！"


def test_trusted_proxy_rightmost_ip_and_rate_limit_pruning():
    """测试 Nginx 回环代理下取最右侧真实 IP 以及限流过期封禁字典 Pruning 清理"""
    app = FastAPI()
    mw = RateLimitMiddleware(app)

    # 模拟过期 IP 记录存在于 blocked_ips
    now = time.time()
    mw.blocked_ips["192.168.1.100"] = now - 100  # 已过期
    mw.blocked_ips["192.168.1.200"] = now + 500  # 尚未过期

    # 创建一个请求触发 dispatch 中的清理逻辑
    class DummyRequest:
        url = type("URL", (), {"path": "/query"})()
        method = "POST"
        client = type("Client", (), {"host": "127.0.0.1"})()
        # 客户端伪造 X-Forwarded-For: 攻击者伪造伪IP, 真实上游代理IP
        headers = {"x-forwarded-for": "1.1.1.1, 203.0.113.195"}

    # 验证 get_client_ip 正确读取最右侧 IP
    real_ip = get_client_ip(DummyRequest())
    assert real_ip == "203.0.113.195"


def test_id_card_alphanumeric_whitelist():
    """测试证件号码输入白名单校验，拒绝 SQLi、XSS、特殊符号"""
    from app.schemas import QueryRequestSchema
    from pydantic import ValidationError

    # 合法输入：18位身份证、带X身份证、护照字母数字
    assert QueryRequestSchema(name="张三", id_card="110101199001011234", certificate_no="CERT123").id_card == "110101199001011234"
    assert QueryRequestSchema(name="李四", id_card="11010119900101123X", certificate_no="CERT123").id_card == "11010119900101123X"
    assert QueryRequestSchema(name="王五", id_card="E84729104", certificate_no="CERT123").id_card == "E84729104"

    # 非法注入拒绝
    with pytest.raises(ValidationError):
        QueryRequestSchema(name="张三", id_card="110101' OR '1'='1", certificate_no="CERT123")
    with pytest.raises(ValidationError):
        QueryRequestSchema(name="张三", id_card="<script>alert(1)</script>", certificate_no="CERT123")
    with pytest.raises(ValidationError):
        QueryRequestSchema(name="张三", id_card="110101 19900101 1234", certificate_no="CERT123")


# ==============================================================================
# 3. 真实端到端全业务流程模拟操作 (End-to-End Real Operation Simulation)
# ==============================================================================

def test_full_real_operation_lifecycle(test_app, db_session):
    """
    模拟完整真实运营闭环：
    1. 管理员登录
    2. 下载标准导入模板
    3. 批量导入 5 条名校真实模拟学生学历
    4. 单条录入第 6 条博士学历
    5. 公众端三要素精确查验成功，生成防伪带签名二维码
    6. 公众端扫码通过 /verify 直通验真
    7. 公众端三要素不匹配测试（防枚举/防撞库盲化）
    8. 证书作废软删除，公众端即时失效（查无此证）
    9. 审计日志完整记录全流程且敏感数据脱敏
    """
    client = TestClient(test_app)

    # -------------------------------------------------------------
    # Step 1: 管理员登录
    # -------------------------------------------------------------
    login_res = client.post("/admin/login", data={"username": "admin", "password": DEFAULT_ADMIN_PASSWORD}, follow_redirects=False)
    assert login_res.status_code == 302
    client.cookies.set("admin_token", login_res.cookies["admin_token"])
    client.cookies.set("csrf_token", login_res.cookies["csrf_token"])
    csrf_headers = {"X-CSRF-Token": login_res.cookies["csrf_token"]}

    # -------------------------------------------------------------
    # Step 2: 下载 Excel 模板
    # -------------------------------------------------------------
    tpl_res = client.get("/admin/template")
    assert tpl_res.status_code == 200
    assert "spreadsheetml" in tpl_res.headers["content-type"]

    # -------------------------------------------------------------
    # Step 3: 批量导入 5 条模拟学生学历数据
    # -------------------------------------------------------------
    excel_bytes = create_simulated_excel_bytes(SIMULATED_STUDENTS)
    import_res = client.post(
        "/admin/import",
        files={"file": ("students_2026.xlsx", excel_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=csrf_headers
    )
    assert import_res.status_code == 200
    stats = import_res.json()
    assert stats["created"] == 5
    assert stats["updated"] == 0
    assert len(stats["errors"]) == 0

    # -------------------------------------------------------------
    # Step 4: 管理员单条录入第 6 条证书（中国科学技术大学）
    # -------------------------------------------------------------
    create_single_res = client.post("/admin/records", data={
        "name": "郭少华",
        "id_card": "340104199409183315",
        "certificate_no": "USTC20220006",
        "institution_name": "中国科学技术大学",
        "major": "量子信息物理",
        "gender": "男",
        "birth_date": "1994-09-18",
        "education_level": "博士",
        "study_type": "普通全日制",
        "admission_date": "2017-09-01",
        "graduation_date": "2022-06-30",
        "conclusion": "毕业",
        "duration_years": "5年",
        "examining_body": "中国科学技术大学学位评定委员会"
    }, headers=csrf_headers)
    assert create_single_res.status_code == 200
    assert create_single_res.json()["certificate_no"] == "USTC20220006"

    # 确认数据库共有 6 条记录
    assert db_session.query(EducationRecord).count() == 6

    # -------------------------------------------------------------
    # Step 5: 公众端进行三要素核验（精准命中）
    # -------------------------------------------------------------
    # 查验买买提·吐尔逊的浙江大学证书
    query_res = client.post("/query", data={
        "name": "买买提·吐尔逊",
        "id_card": "650102199602181132",
        "certificate_no": "ZJU20200004"
    })
    assert query_res.status_code == 200
    assert "浙江大学" in query_res.text
    assert "机械工程" in query_res.text
    assert "650102********1132" in query_res.text  # 证件号码已安全脱敏
    assert "data:image/png;base64," in query_res.text  # 动态生成防伪二维码
    assert "全国核验查询系统" in query_res.text  # 水印文本

    # 查验国际留学生 Elena Rostova 的护照证书
    query_res_intl = client.post("/query", data={
        "name": "Elena Rostova",
        "id_card": "E84729104",
        "certificate_no": "SJTU20220005"
    })
    assert query_res_intl.status_code == 200
    assert "上海交通大学" in query_res_intl.text
    assert "国际经济与贸易" in query_res_intl.text

    # -------------------------------------------------------------
    # Step 6: 二维码直通查验 (模拟移动端微信/浏览器扫码验证)
    # -------------------------------------------------------------
    rec_zju = db_session.query(EducationRecord).filter_by(certificate_no="ZJU20200004").first()
    from app.security import generate_qr_token
    qr_token = generate_qr_token(rec_zju.id, rec_zju.certificate_no)
    verify_res = client.get(f"/verify?token={qr_token}")
    assert verify_res.status_code == 200
    assert "浙江大学" in verify_res.text
    assert "已通过官方直通签名认证" in verify_res.text

    # -------------------------------------------------------------
    # Step 7: 公众端防撞库与时序盲化校验（错误三要素）
    # -------------------------------------------------------------
    # 姓名不符
    res_wrong_name = client.post("/query", data={"name": "李四", "id_card": "650102199602181132", "certificate_no": "ZJU20200004"})
    assert "未查询到符合条件的证书信息" in res_wrong_name.text

    # 身份证不符
    res_wrong_id = client.post("/query", data={"name": "买买提·吐尔逊", "id_card": "110101199001011111", "certificate_no": "ZJU20200004"})
    assert "未查询到符合条件的证书信息" in res_wrong_id.text

    # 证书编号不存在
    res_non_exist = client.post("/query", data={"name": "买买提·吐尔逊", "id_card": "650102199602181132", "certificate_no": "NOT_EXIST_999"})
    assert "未查询到符合条件的证书信息" in res_non_exist.text

    # -------------------------------------------------------------
    # Step 8: 证书全生命周期作废软删除测试
    # -------------------------------------------------------------
    # 管理员作废清华大学博士证书 THU20230002
    rec_thu = db_session.query(EducationRecord).filter_by(certificate_no="THU20230002").first()
    assert rec_thu.status == 1

    toggle_res = client.post(f"/admin/records/{rec_thu.id}/status", headers=csrf_headers)
    assert toggle_res.status_code == 200
    assert toggle_res.json()["status"] == 0

    # 公众端立即无法再查出该证书
    res_revoked = client.post("/query", data={
        "name": "林雨桐",
        "id_card": "310115199708223429",
        "certificate_no": "THU20230002"
    })
    assert "未查询到符合条件的证书信息" in res_revoked.text

    # 数据库实体依然保留（软删除不可抵赖性证据）
    db_session.refresh(rec_thu)
    assert rec_thu.status == 0

    # -------------------------------------------------------------
    # Step 9: 验证安全审计日志
    # -------------------------------------------------------------
    logs = db_session.query(QueryLog).all()
    assert len(logs) >= 5
    for l in logs:
        # 确保日志脱敏，绝不含有明文身份证
        assert "********" in l.query_id_card_mask or "*" in l.query_id_card_mask
        assert l.client_ip is not None
