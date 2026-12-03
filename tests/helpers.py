import re


def login_admin(client, password, username="admin"):
    """登录前置 CSRF 双重提交：先 GET 登录页领表单 token，再携 Cookie + 表单字段提交。

    注：login_csrf Cookie 带 secure 标记，TestClient 走 http 不会自动回传，
    这里显式写回 jar，等价于浏览器在 https 下的行为。
    """
    page = client.get("/admin/login")
    m = re.search(r'name="login_csrf_token" value="([^"]+)"', page.text)
    token = m.group(1) if m else ""
    client.cookies.set("login_csrf", page.cookies.get("login_csrf", token))
    return client.post(
        "/admin/login",
        data={"username": username, "password": password, "login_csrf_token": token},
        follow_redirects=False,
    )
