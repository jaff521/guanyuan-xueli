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

    # 3. 静态文件访问校验
    r_css = client.get("/static/css/style.css")
    assert r_css.status_code == 200
    assert "font-family" in r_css.text
