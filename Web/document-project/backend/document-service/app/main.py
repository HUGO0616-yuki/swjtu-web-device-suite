"""
Document Backend - FastAPI应用入口
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.database import init_db
from app.redis_client import init_redis

# 导入路由
from app.api.v1 import router as v1_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    print(f"[INFO] {settings.SERVICE_NAME} 启动中...")
    init_db()
    init_redis()
    print(f"[SUCCESS] {settings.SERVICE_NAME} 启动完成")
    print(f"[INFO] 服务地址: http://localhost:{settings.SERVICE_PORT}")
    yield
    print(f"[INFO] {settings.SERVICE_NAME} 正在关闭...")


# 创建FastAPI应用
app = FastAPI(
    title="Document Backend Service",
    description="文档管理服务：文档上传、下载、审批、版本管理",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册v1路由
app.include_router(v1_router, prefix="/api/v1/documents")


@app.get("/")
async def root():
    return {"service": settings.SERVICE_NAME, "status": "running"}


@app.get("/health")
async def health_check():
    return {"service": settings.SERVICE_NAME, "status": "healthy"}
