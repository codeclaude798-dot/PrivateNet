"""
JWT authentication utilities and auth router for PrivateNet.
"""
from __future__ import annotations

import uuid
import bcrypt
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.limiter import limiter
from app.models import AuditLog, TokenBlacklist, User
from app.schemas import PasswordChangeRequest, Token, TokenData, UserCreate, UserResponse

log = structlog.get_logger(__name__)

# ── Password hashing ─────────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain[:72].encode("utf-8"), salt).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain[:72].encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


# ── JWT helpers ───────────────────────────────────────────────────────────────

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")


def create_access_token(
    data: dict, expires_delta: Optional[timedelta] = None
) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode["exp"] = expire
    if "jti" not in to_encode:
        to_encode["jti"] = str(uuid.uuid4())
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def verify_token(token: str) -> TokenData:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        username: Optional[str] = payload.get("sub")
        jti: Optional[str] = payload.get("jti")
        if username is None:
            raise credentials_exc
        return TokenData(username=username, jti=jti)
    except JWTError:
        raise credentials_exc


# ── FastAPI dependencies ──────────────────────────────────────────────────────


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    token_data = verify_token(token)

    # SEC-002: Check token revocation blacklist
    if token_data.jti:
        result = await db.execute(
            select(TokenBlacklist).where(TokenBlacklist.jti == token_data.jti)
        )
        if result.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    result = await db.execute(
        select(User).where(User.username == token_data.username)
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive account.",
        )
    return current_user


async def get_current_admin_user(
    current_user: User = Depends(get_current_active_user),
) -> User:
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return current_user


# ── Auth router ───────────────────────────────────────────────────────────────

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/token", response_model=Token)
@limiter.limit("10/minute")
async def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(OAuth2PasswordRequestForm),
    db: AsyncSession = Depends(get_db),
) -> Token:
    """Obtain a JWT access token using username + password."""
    result = await db.execute(
        select(User).where(User.username == form_data.username)
    )
    user: Optional[User] = result.scalar_one_or_none()

    if user is None or not verify_password(form_data.password, user.hashed_password):
        log.warning(
            "auth.login_failed",
            username=form_data.username,
            ip=request.client.host if request.client else None,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account disabled.",
        )

    # Update last login timestamp
    user.last_login = datetime.now(timezone.utc)

    # Audit log
    db.add(
        AuditLog(
            user_id=user.id,
            action="login",
            resource="auth",
            ip_address=request.client.host if request.client else None,
        )
    )
    await db.commit()

    access_token = create_access_token(data={"sub": user.username})
    log.info("auth.login_success", username=user.username)
    return Token(access_token=access_token)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    user_in: UserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _current_admin: User = Depends(get_current_admin_user),
) -> UserResponse:
    """
    Register a new user.  Admin-protected: only an existing admin may create
    new accounts.  (The bootstrap admin is created automatically on startup.)
    """
    # Check uniqueness
    result = await db.execute(
        select(User).where(User.username == user_in.username)
    )
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{user_in.username}' is already taken.",
        )

    new_user = User(
        username=user_in.username,
        hashed_password=hash_password(user_in.password),
        is_admin=user_in.is_admin,
    )
    db.add(new_user)
    db.add(
        AuditLog(
            user_id=_current_admin.id,
            action="user_created",
            resource=f"user:{user_in.username}",
            ip_address=request.client.host if request.client else None,
        )
    )
    await db.commit()
    await db.refresh(new_user)

    log.info("auth.user_created", username=new_user.username, by=_current_admin.username)
    return UserResponse.model_validate(new_user)


@router.get("/me", response_model=UserResponse)
async def read_current_user(
    current_user: User = Depends(get_current_active_user),
) -> UserResponse:
    """Return the currently authenticated user's profile."""
    return UserResponse.model_validate(current_user)


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(
    request: Request,
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict[str, str]:
    """
    Revoke the current bearer token by adding its jti to the token blacklist.
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        jti = payload.get("jti")
        exp_ts = payload.get("exp")
        exp_dt = (
            datetime.fromtimestamp(exp_ts, tz=timezone.utc)
            if exp_ts
            else datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        if jti:
            db.add(TokenBlacklist(jti=jti, expires_at=exp_dt))
            db.add(
                AuditLog(
                    user_id=current_user.id,
                    action="logout",
                    resource="auth",
                    ip_address=request.client.host if request.client else None,
                )
            )
            await db.commit()
    except Exception as e:
        log.warning("auth.logout_parse_error", error=str(e))

    return {"message": "Successfully logged out."}


@router.post("/change-password", status_code=status.HTTP_200_OK)
async def change_password(
    pwd_in: PasswordChangeRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict[str, str]:
    """Change the authenticated user's password."""
    if not verify_password(pwd_in.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password verification failed.",
        )

    current_user.hashed_password = hash_password(pwd_in.new_password)
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="password_changed",
            resource="auth",
            ip_address=request.client.host if request.client else None,
        )
    )
    await db.commit()
    log.info("auth.password_changed", username=current_user.username)
    return {"message": "Password changed successfully."}
