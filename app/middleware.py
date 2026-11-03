import time
from collections import defaultdict
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from app.config import get_settings

settings = get_settings()

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        # 严格防御点击劫持与钓鱼套壳
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "frame-ancestors 'none';"
        )
        if not settings.DEBUG:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            if "server" in response.headers:
                del response.headers["server"]
        return response

def get_client_ip(request: Request) -> str:
    """真实 IP 信任链：仅在来自可信代理回环时读取 X-Forwarded-For。"""
    direct_ip = request.client.host if request.client else "127.0.0.1"
    if direct_ip in settings.TRUSTED_PROXIES:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            # 取最右侧条目：Nginx $proxy_add_x_forwarded_for 将真实 IP 追加在末尾，最左侧为客户端可伪造值
            return forwarded.split(",")[-1].strip()
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip.strip()
    return direct_ip

class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        # 进程内内存态限流：仅适用于单 worker 部署；多进程/多实例需外置 Redis 等共享存储
        self.ip_buckets = defaultdict(list)
        self.blocked_ips = {}

    async def dispatch(self, request: Request, call_next):
        # 针对前台查询与后台登录进行严格频控与防爆破熔断
        if request.url.path in ["/query", "/admin/login"] and request.method == "POST":
            client_ip = get_client_ip(request)
            now = time.time()

            # 清理已过期的封禁记录，避免无界增长
            for ip in [ip for ip, t in self.blocked_ips.items() if now >= t]:
                del self.blocked_ips[ip]

            # 检查熔断封禁
            if client_ip in self.blocked_ips:
                unblock_time = self.blocked_ips[client_ip]
                if now < unblock_time:
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "请求异常频繁，已被临时封禁，请稍后重试"}
                    )
                else:
                    del self.blocked_ips[client_ip]

            # 令牌桶滚动清理
            history = self.ip_buckets[client_ip]
            self.ip_buckets[client_ip] = [t for t in history if now - t < 60]
            if len(self.ip_buckets[client_ip]) >= settings.RATE_LIMIT_PER_MINUTE:
                self.blocked_ips[client_ip] = now + 900  # 封禁 15 分钟
                return JSONResponse(
                    status_code=429,
                    content={"detail": "请求过于频繁，触发风控保护"}
                )
            self.ip_buckets[client_ip].append(now)

        return await call_next(request)
