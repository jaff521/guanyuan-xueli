from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, Depends, Request, Form, UploadFile, File, Header, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import hmac
import jwt
from app.database import get_db
from app.config import get_settings
from app.models import AdminUser, EducationRecord, QueryLog, utc_now
from app.security import verify_password, hash_id_card, encrypt_id_card, generate_csrf_token
from app.services.excel_service import import_education_excel, generate_excel_template, MAX_IMPORT_SIZE_BYTES

router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()

def get_current_admin(request: Request, db: Session = Depends(get_db)) -> AdminUser:
    token = request.cookies.get("admin_token")
    if not token:
        raise HTTPException(status_code=401, detail="未登录")
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        admin_id = int(payload.get("sub"))
        admin = db.query(AdminUser).filter_by(id=admin_id, is_active=True).first()
        if not admin:
            raise HTTPException(status_code=401, detail="用户不存在")
        return admin
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="会话失效")


def verify_csrf_token(
    request: Request,
    x_csrf_token: str = Header(default="", alias="X-CSRF-Token"),
) -> None:
    """双重提交 Cookie 校验：请求头 X-CSRF-Token 必须与 csrf_token Cookie 一致。"""
    cookie_token = request.cookies.get("csrf_token", "")
    if not cookie_token or not x_csrf_token or not hmac.compare_digest(cookie_token, x_csrf_token):
        raise HTTPException(status_code=403, detail="CSRF 校验失败，请刷新页面后重试")


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    # 登录前置 CSRF：GET 时下发 login_csrf Cookie 并内嵌到表单，POST 做双重提交比对，
    # 阻断第三方站点跨站强制登录管理员 / 恶意刷失败计数锁死账号。
    token = generate_csrf_token()
    res = templates.TemplateResponse(request=request, name="admin/login.html", context={
        "error": None,
        "login_csrf_token": token
    })
    res.set_cookie(key="login_csrf", value=token, httponly=False, samesite="lax", secure=not settings.DEBUG)
    return res

@router.post("/login")
async def do_login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    login_csrf_token: str = Form(""),
    db: Session = Depends(get_db)
):
    cookie_csrf = request.cookies.get("login_csrf", "")
    if not cookie_csrf or not login_csrf_token or not hmac.compare_digest(cookie_csrf, login_csrf_token.strip()):
        return templates.TemplateResponse(request=request, name="admin/login.html", context={
            "error": "校验令牌缺失或过期，请刷新页面后重试",
            "login_csrf_token": generate_csrf_token()
        }, status_code=403)

    admin = db.query(AdminUser).filter_by(username=username).first()
    now = utc_now()

    if admin and admin.locked_until and now < admin.locked_until:
        remain_min = max(1, int((admin.locked_until - now).total_seconds() / 60))
        return templates.TemplateResponse(request=request, name="admin/login.html", context={
            "error": f"连续登录失败超限，账号已被锁定，请 {remain_min} 分钟后再试",
            "login_csrf_token": cookie_csrf
        }, status_code=400)

    if not admin or not verify_password(password, admin.password_hash):
        if admin:
            admin.failed_attempts += 1
            if admin.failed_attempts >= settings.LOGIN_MAX_ATTEMPTS:
                admin.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
            db.commit()
        return templates.TemplateResponse(request=request, name="admin/login.html", context={
            "error": "用户名或密码错误",
            "login_csrf_token": cookie_csrf
        }, status_code=400)

    # 登录成功重置失败计数与锁
    admin.failed_attempts = 0
    admin.locked_until = None
    admin.last_login_at = now
    db.commit()

    token = jwt.encode(
        {"sub": str(admin.id), "exp": now + timedelta(hours=8)},
        settings.SECRET_KEY,
        algorithm="HS256"
    )
    res = RedirectResponse(url="/admin/dashboard", status_code=302)
    res.set_cookie(key="admin_token", value=token, httponly=True, samesite="strict", secure=not settings.DEBUG)
    res.set_cookie(key="csrf_token", value=generate_csrf_token(), httponly=False, samesite="strict", secure=not settings.DEBUG)
    return res

@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    records = db.query(EducationRecord).order_by(EducationRecord.id.desc()).limit(100).all()
    logs = db.query(QueryLog).order_by(QueryLog.id.desc()).limit(50).all()
    return templates.TemplateResponse(request=request, name="admin/dashboard.html", context={
        "admin": admin,
        "records": records,
        "logs": logs
    })

# 单条录入证书
@router.post("/records", dependencies=[Depends(verify_csrf_token)])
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

# 状态切换（有效 1 / 作废 0，全站统一软删除机制）
@router.post("/records/{record_id}/status", dependencies=[Depends(verify_csrf_token)])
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

@router.post("/import", dependencies=[Depends(verify_csrf_token)])
async def import_excel(
    file: UploadFile = File(...),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    content = await file.read(MAX_IMPORT_SIZE_BYTES + 1)
    if len(content) > MAX_IMPORT_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 10MB 上限")
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(status_code=415, detail="仅支持 .xlsx 格式文件")
    if not content.startswith(b"PK\x03\x04"):
        raise HTTPException(status_code=400, detail="文件不是有效的 xlsx（ZIP）格式")
    stats = import_education_excel(db, content)
    return stats
