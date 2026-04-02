"""
Shared Backend - FastAPI应用入口
"""
import json
import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.core.request_context import clear_request_context, set_request_context
from app.core.rate_limit import limiter
from app.database import check_db_connection, init_db
from app.redis_client import check_redis_connection, init_redis

# 导入路由
from app.api.v1 import router as v1_router
from app.api.internal import router as internal_router

logger = logging.getLogger("shared.request")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理

    启动时：初始化数据库和Redis
    关闭时：清理资源
    """
    # 启动时执行
    print(f"[INFO] {settings.SERVICE_NAME} 启动中...")
    print(f"[INFO] 环境: {settings.APP_ENV}")
    print(f"[INFO] 调试模式: {settings.DEBUG}")

    if settings.TESTING:
        print("[INFO] TESTING mode enabled, skip init_db/init_redis")
    else:
        settings.validate_runtime_security()
        # 初始化数据库
        init_db()
        print(f"[SUCCESS] 数据库初始化完成")

        # 初始化Redis
        init_redis()
        print(f"[SUCCESS] Redis初始化完成")

    print(f"[SUCCESS] {settings.SERVICE_NAME} 启动完成")
    print(f"[INFO] 服务地址: http://{settings.SERVICE_NAME}:{settings.SERVICE_PORT}")
    print(f"[INFO] API文档: http://{settings.SERVICE_NAME}:{settings.SERVICE_PORT}/docs")

    yield

    # 关闭时执行
    print(f"[INFO] {settings.SERVICE_NAME} 正在关闭...")


# 创建FastAPI应用
# 生产环境禁用 API 文档，防止泄露接口信息
_is_prod = settings.is_production_like()
app = FastAPI(
    title="Shared Backend Service",
    description="共享服务：用户认证、用户管理、操作日志",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
    openapi_url=None if _is_prod else "/openapi.json"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Internal-API-Key"],
)

# 添加速率限制中间件
app.add_middleware(SlowAPIMiddleware)
app.state.limiter = limiter


# 速率限制异常处理
@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    """处理速率限制异常"""
    return Response(
        content='{"error": "rate_limit_exceeded", "message": "请求过于频繁，请稍后再试"}',
        status_code=429,
        media_type="application/json"
    )

# 注册v1路由（对外API）
app.include_router(v1_router, prefix="/api/v1")

# 注册内部路由（供其他服务调用）
app.include_router(internal_router, prefix="/internal")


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


@app.get("/")
async def root():
    """根路径"""
    return {
        "service": settings.SERVICE_NAME,
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check(response: Response):
    """健康检查"""
    checks = {
        "database": check_db_connection(),
        "redis": check_redis_connection(),
    }
    healthy = all(checks.values())
    if not healthy:
        response.status_code = 503
    return {
        "service": settings.SERVICE_NAME,
        "status": "healthy" if healthy else "unhealthy",
        "checks": checks,
    }
