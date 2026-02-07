"""
FastAPI 主应用
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.database import init_db
from app.redis_client import init_redis
from app.api.v1 import router as v1_router
from app.api.v1.websocket import router as websocket_router

__version__ = "1.0.0"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理

    启动时：初始化数据库和 Redis
    关闭时：清理资源
    """
    # 启动时执行
    print(f"[INFO] {settings.APP_NAME} 启动中...")
    print(f"[INFO] 环境: {settings.APP_ENV}")
    print(f"[INFO] 调试模式: {settings.DEBUG}")

    # 初始化数据库
    init_db()

    # 初始化 Redis
    init_redis()

    print(f"[SUCCESS] {settings.APP_NAME} 启动完成")
    print(f"[INFO] 服务地址: http://{settings.HOST}:{settings.PORT}")
    print(f"[INFO] API 文档: http://{settings.HOST}:{settings.PORT}/docs")

    yield

    # 关闭时执行
    print(f"[INFO] {settings.APP_NAME} 正在关闭...")


# 创建 FastAPI 应用
app = FastAPI(
    title=settings.APP_NAME,
    description="分布式设备监控系统 API",
    version=__version__,
    lifespan=lifespan,
)

# 配置 CORS
# 开发环境：允许所有 localhost 端口
if settings.DEBUG:
    cors_origins = ["http://localhost:*", "http://127.0.0.1:*"] + settings.CORS_ORIGINS
else:
    cors_origins = settings.CORS_ORIGINS

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.DEBUG else cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册 v1 路由
app.include_router(v1_router, prefix="/api")

# 注册 WebSocket 路由
app.include_router(websocket_router, prefix="/api/v1")


# 健康检查接口
@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": __version__,
        "environment": settings.APP_ENV
    }


# 根路径
@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "Welcome to Monitor-webAPI",
        "docs": "/docs",
        "health": "/health"
    }
