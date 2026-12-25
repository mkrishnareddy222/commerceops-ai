from datetime import UTC, datetime

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_roles
from app.auth.schemas import (
    AuthTokens,
    LoginRequest,
    RefreshRequest,
    SignupRequest,
    UserResponse,
)
from app.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.auth import RefreshSession, User, UserRole

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])


def to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/signup", response_model=UserResponse, status_code=201)
def signup(request: SignupRequest, db: Session = Depends(get_db)) -> UserResponse:
    existing = db.scalar(select(User).where(User.email == str(request.email).lower()))
    if existing is not None:
        raise HTTPException(status_code=409, detail="An account already exists")

    user = User(
        email=str(request.email).lower(),
        display_name=request.display_name.strip(),
        password_hash=hash_password(request.password),
        role=UserRole.EMPLOYEE.value,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return to_user_response(user)


@router.post("/login", response_model=AuthTokens)
def login(request: LoginRequest, db: Session = Depends(get_db)) -> AuthTokens:
    user = db.scalar(select(User).where(User.email == str(request.email).lower()))
    if user is None or not verify_password(request.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is inactive")

    access_token = create_access_token(user.id, user.role)
    refresh_token, jti, expires = create_refresh_token(user.id)
    db.add(
        RefreshSession(
            user_id=user.id,
            token_jti=jti,
            expires_at=expires,
        )
    )
    db.commit()

    return AuthTokens(
        access_token=access_token,
        refresh_token=refresh_token,
    )


@router.post("/logout", status_code=204)
def logout(
    request: RefreshRequest,
    db: Session = Depends(get_db),
) -> None:
    try:
        payload = decode_token(request.refresh_token)
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token") from None

    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    session = db.scalar(
        select(RefreshSession).where(
            RefreshSession.token_jti == payload.get("jti"),
            RefreshSession.revoked_at.is_(None),
        )
    )
    if session is not None:
        session.revoked_at = datetime.now(UTC)
        db.commit()


@router.post("/refresh", response_model=AuthTokens)
def refresh(
    request: RefreshRequest,
    db: Session = Depends(get_db),
) -> AuthTokens:
    try:
        payload = decode_token(request.refresh_token)
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token") from None

    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    session = db.scalar(
        select(RefreshSession).where(
            RefreshSession.token_jti == payload.get("jti"),
            RefreshSession.revoked_at.is_(None),
        )
    )
    if session is None:
        raise HTTPException(status_code=401, detail="Refresh session is revoked")

    user = db.scalar(select(User).where(User.id == payload.get("sub")))
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User is unavailable")

    session.revoked_at = datetime.now(UTC)
    access_token = create_access_token(user.id, user.role)
    refresh_token, jti, expires = create_refresh_token(user.id)
    db.add(
        RefreshSession(
            user_id=user.id,
            token_jti=jti,
            expires_at=expires,
        )
    )
    db.commit()

    return AuthTokens(
        access_token=access_token,
        refresh_token=refresh_token,
    )


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> UserResponse:
    return to_user_response(user)


@router.get("/approver-check")
def approver_check(user: User = Depends(require_roles("approver", "admin"))) -> dict:
    return {"allowed": True, "role": user.role}
