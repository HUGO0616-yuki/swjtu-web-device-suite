"""
Shared Backend - FastAPI应用入口
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.database import init_db
from app.redis_client import init_redis

# 导入路由
from app.api.v1 import router as v1_router
from app.api.internal import router as internal_router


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
app = FastAPI(
    title="Shared Backend Service",
    description="共享服务：用户认证、用户管理、操作日志",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册v1路由（对外API）
app.include_router(v1_router, prefix="/api/v1/shared")

# 注册内部路由（供其他服务调用）
app.include_router(internal_router, prefix="/internal")


@app.get("/")
async def root():
    """根路径"""
    return {
        "service": settings.SERVICE_NAME,
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "service": settings.SERVICE_NAME,
        "status": "healthy"
    }
