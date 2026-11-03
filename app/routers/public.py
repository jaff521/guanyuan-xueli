import io
import base64
from datetime import datetime
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from pydantic import ValidationError
import qrcode
from app.database import get_db
from app.config import get_settings
from app.schemas import QueryRequestSchema
from app.services.query_service import verify_three_factors
from app.middleware import get_client_ip
from app.security import mask_id_card, generate_qr_token, verify_qr_token
from app.models import EducationRecord

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
settings = get_settings()

def _get_context(request: Request, extra: dict = None) -> dict:
    ctx = {
        "request": request,
        "system_title": settings.APP_NAME,
        "system_subtitle": settings.APP_SUBTITLE,
        "footer_text": "全国职业技能与学历证书数据核验中心 版权所有",
        "watermark_text": f"{settings.APP_NAME} · {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    }
    if extra:
        ctx.update(extra)
    return ctx

def _generate_qr_base64(url: str) -> str:
    qr = qrcode.QRCode(box_size=4, border=1)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#003366", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")

@router.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context=_get_context(request))

@router.post("/query", response_class=HTMLResponse)
async def handle_query(
    request: Request,
    name: str = Form(...),
    id_card: str = Form(...),
    certificate_no: str = Form(...),
    consent: bool = Form(True),
    db: Session = Depends(get_db)
):
    # 严格 Pydantic 白名单校验；校验不通过均无差别返回统一样式空结果
    try:
        validated = QueryRequestSchema(
            name=name,
            id_card=id_card,
            certificate_no=certificate_no,
            consent=consent
        )
    except (ValidationError, ValueError):
        return templates.TemplateResponse(request=request, name="empty.html", context=_get_context(request))

    client_ip = get_client_ip(request)
    user_agent = request.headers.get("user-agent", "")
    is_matched, record = verify_three_factors(
        db=db,
        name=validated.name,
        id_card=validated.id_card,
        certificate_no=validated.certificate_no,
        client_ip=client_ip,
        user_agent=user_agent
    )
    if not is_matched or not record:
        return templates.TemplateResponse(request=request, name="empty.html", context=_get_context(request))

    # 生成防篡改带签名的 QR 直通 Token
    token = generate_qr_token(
        record_id=record.id,
        cert_no=record.certificate_no,
        expires_hours=settings.QR_TOKEN_EXPIRE_HOURS
    )
    verify_url = str(request.base_url).rstrip("/") + f"/verify?token={token}"
    qr_data = _generate_qr_base64(verify_url)

    return templates.TemplateResponse(request=request, name="result.html", context=_get_context(request, {
        "record": record,
        "masked_id_card": mask_id_card(validated.id_card),
        "qr_code_data": qr_data
    }))

@router.get("/verify", response_class=HTMLResponse)
async def verify_token_endpoint(request: Request, token: str, db: Session = Depends(get_db)):
    is_valid, payload = verify_qr_token(token)
    if not is_valid:
        return templates.TemplateResponse(request=request, name="empty.html", context=_get_context(request))

    record = db.query(EducationRecord).filter_by(
        id=payload.get("id"),
        certificate_no=payload.get("cert_no"),
        status=1
    ).first()

    if not record:
        return templates.TemplateResponse(request=request, name="empty.html", context=_get_context(request))

    return templates.TemplateResponse(request=request, name="result.html", context=_get_context(request, {
        "record": record,
        "masked_id_card": "已通过官方直通签名认证",
        "qr_code_data": None
    }))
