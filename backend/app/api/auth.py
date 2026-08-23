"""认证：注册 / 登录 / 登出 / 当前用户。"""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.security import (
    get_current_user,
    hash_password,
    issue_token,
    revoke_token,
    verify_password,
)
from app.db import get_db
from app.models import User
from app.schemas import LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _login_response(db: Session, user: User) -> TokenOut:
    return TokenOut(token=issue_token(db, user.id), user=UserOut.model_validate(user))


@router.post("/register", response_model=TokenOut)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(400, "用户名已被注册")
    user = User(username=body.username, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return _login_response(db, user)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == body.username).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "用户名或密码错误")
    return _login_response(db, user)


@router.post("/logout")
def logout(request: Request, user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    revoke_token(db, request.headers.get("Authorization", "").removeprefix("Bearer ").strip())
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
