from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.config import get_settings, validate_production_settings
from app.database import Base, engine, SessionLocal
from app.seed import init_database
from app.middleware import SecurityHeadersMiddleware, RateLimitMiddleware
from app.routers import public, admin

settings = get_settings()

# 数据库自动初始化与 Seed
Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    init_database(db)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 生产启动前安全校验（密钥/管理员密码 fail-fast）
    validate_production_settings()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url=None,
    lifespan=lifespan
)

# 挂载中间件
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)

# 挂载静态文件与路由
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(public.router)
app.include_router(admin.router)

if __name__ == "__main__":
    import uvicorn
    validate_production_settings()
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.DEBUG)
