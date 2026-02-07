"""
认证调试端点
"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User

router = APIRouter(prefix="/debug", tags=["调试"])


@router.get("/users")
async def list_users(db: Session = Depends(get_db)):
    """列出所有用户"""
    users = db.query(User).all()
    return {
        "count": len(users),
        "users": [
            {
                "id": u.id,
                "username": u.username,
                "nickname": u.nickname,
                "status": u.status
            }
            for u in users
        ]
    }


@router.get("/user/{username}")
async def get_user(username: str, db: Session = Depends(get_db)):
    """获取用户详情"""
    user = db.query(User).filter(User.username == username).first()
    if not user:
        return {"error": "User not found"}
    return {
        "id": user.id,
        "username": user.username,
        "password_hash": user.password_hash[:30] + "...",
        "nickname": user.nickname
    }


@router.post("/verify")
async def verify_password_test(request: Request, db: Session = Depends(get_db)):
    """测试密码验证"""
    try:
        from app.core.security import verify_password
        import json

        # 读取请求体
        body = await request.body()
        data = json.loads(body)

        username = data.get("username")
        password = data.get("password")

        print(f"[DEBUG] Username: {username}, Password: {password}")

        user = db.query(User).filter(User.username == username).first()
        if not user:
            print("[DEBUG] User not found")
            return {"error": "User not found"}

        print(f"[DEBUG] User found: {user.username}")
        print(f"[DEBUG] Password hash: {user.password_hash[:30]}...")

        result = verify_password(password, user.password_hash)
        print(f"[DEBUG] Verification result: {result}")

        return {
            "username": username,
            "password_correct": result
        }
    except Exception as e:
        print(f"[ERROR] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return {"error": str(e)}
