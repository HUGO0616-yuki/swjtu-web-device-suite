# -*- coding: utf-8 -*-
"""
Document Backend - FastAPI Application Entry Point
"""
import json
import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import HTTPException as FastAPIHTTPException
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.core.request_context import clear_request_context, set_request_context
from app.core.rate_limit import limiter
from app.database import check_db_connection, init_db
from app.redis_client import check_redis_connection, init_redis
from app.core.response import error

# Import routers
from app.api.v1 import router as v1_router

logger = logging.getLogger("document.request")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle management"""
    print(f"[INFO] {settings.SERVICE_NAME} starting...")
    if settings.TESTING:
        print("[INFO] TESTING mode enabled, skip init_db/init_redis")
    else:
        settings.validate_runtime_security()
        init_db()
        init_redis()
    print(f"[SUCCESS] {settings.SERVICE_NAME} started successfully")
    print(f"[INFO] Service URL: http://localhost:{settings.SERVICE_PORT}")
    yield
    from app.api.internal.auth_client import close_shared_client
    await close_shared_client()
    print(f"[INFO] {settings.SERVICE_NAME} shutting down...")


# Create FastAPI application
# 生产环境禁用 API 文档，防止泄露接口信息
_is_prod = settings.is_production_like()
app = FastAPI(
    title="Document Backend Service",
    description="Document Management Service: Upload, Download, Approval, Version Control",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
    openapi_url=None if _is_prod else "/openapi.json",
    # 启用尾斜杠重定向（/documents/ -> /documents）。
    # CORS 中间件会自动给 307 重定向响应附加跨域头，前端无副作用。
    redirect_slashes=True
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)

# 添加速率限制中间件
app.add_middleware(SlowAPIMiddleware)
app.state.limiter = limiter


# 速率限制异常处理
@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    """处理速率限制异常"""
    return JSONResponse(
        status_code=429,
        content={"code": "RATE_LIMIT_EXCEEDED", "message": "请求过于频繁，请稍后再试"}
    )

# Register v1 router
app.include_router(v1_router, prefix="/api/v1")


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid4().hex
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    set_request_context(
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        ip_address=client_ip,
        user_agent=user_agent,
    )

    started_at = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration_ms = int((time.perf_counter() - started_at) * 1000)
        logger.exception(json.dumps({
            "event": "request_failed",
            "request_id": request_id,
            "service": settings.SERVICE_NAME,
            "method": request.method,
            "path": request.url.path,
            "client_ip": client_ip,
            "response_time_ms": duration_ms,
        }, ensure_ascii=False))
        clear_request_context()
        raise

    duration_ms = int((time.perf_counter() - started_at) * 1000)
    response.headers["X-Request-ID"] = request_id

    # Security response headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = "default-src 'self'"

    logger.info(json.dumps({
        "event": "request_completed",
        "request_id": request_id,
        "service": settings.SERVICE_NAME,
        "method": request.method,
        "path": request.url.path,
        "client_ip": client_ip,
        "status_code": response.status_code,
        "response_time_ms": duration_ms,
    }, ensure_ascii=False))
    clear_request_context()
    return response


# Exception handler - Convert HTTPException to standard response format
@app.exception_handler(FastAPIHTTPException)
async def http_exception_handler(request: Request, exc: FastAPIHTTPException):
    """Convert HTTPException to standard response format"""
    return JSONResponse(
        status_code=exc.status_code,
        content=error(
            code="HTTP_ERROR",
            message=exc.detail
        )
    )


@app.get("/")
async def root():
    return {"service": settings.SERVICE_NAME, "status": "running"}


@app.get("/health")
async def health_check(response: Response):
    """
    健康检查端点

    用于负载均衡器健康检查和服务监控
    """
    checks = {
        "database": check_db_connection(),
        "redis": check_redis_connection(),
        "shared_service": await check_shared_service_connection(),
    }
    healthy = all(checks.values())
    if not healthy:
        response.status_code = 503
    return {
        "service": settings.SERVICE_NAME,
        "status": "healthy" if healthy else "unhealthy",
        "checks": checks,
    }


@app.get("/metrics")
async def metrics():
    """
    简单的监控指标端点

    提供基本的系统监控信息
    """
    import psutil
    from datetime import datetime, timezone

    # 系统资源使用情况
    cpu_percent = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/app')

    # 服务运行时间（通过计算进程启动时间）
    uptime = datetime.now(timezone.utc).timestamp() - psutil.boot_time()

    return {
        "service": settings.SERVICE_NAME,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": uptime,
        "system": {
            "cpu_percent": cpu_percent,
            "memory": {
                "total_gb": round(memory.total / 1024**3, 2),
                "available_gb": round(memory.available / 1024**3, 2),
                "used_percent": memory.percent,
            },
            "disk": {
                "total_gb": round(disk.total / 1024**3, 2),
                "used_gb": round(disk.used / 1024**3, 2),
                "free_gb": round(disk.free / 1024**3, 2),
                "used_percent": disk.percent,
            },
        },
    }


async def check_shared_service_connection() -> bool:
    """检查共享服务连接（异步，复用连接池）"""
    from app.api.internal.auth_client import _get_shared_client
    try:
        client = _get_shared_client()
        response = await client.get(f"{settings.SHARED_SERVICE_URL}/health", timeout=2.0)
        return response.status_code == 200
    except Exception:
        return False


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=settings.SERVICE_PORT)
