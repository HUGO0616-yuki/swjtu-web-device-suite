"""
测试端点
"""
from fastapi import APIRouter

router = APIRouter(prefix="/test", tags=["测试"])


@router.get("/hello")
async def hello():
    """测试端点"""
    return {"message": "Hello World"}


@router.post("/echo")
async def echo(data: dict):
    """回显端点"""
    return {"received": data}
