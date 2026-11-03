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
    assert "全国核验查询系统" in res.text or "全国查询系统" in res.text
    assert "姓" in res.text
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

def test_query_not_found_returns_empty_page(db_session):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db_session

    client = TestClient(app)
    res = client.post("/query", data={
        "name": "不存在用户",
        "id_card": "110101199001019999",
        "certificate_no": "CERT_NOT_EXIST"
    })
    assert res.status_code == 200
    assert "未查询到符合条件的证书信息" in res.text
