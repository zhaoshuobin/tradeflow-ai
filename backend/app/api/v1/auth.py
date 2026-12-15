from fastapi import APIRouter, HTTPException, status
from sqlalchemy import or_, select

from app.core.deps import CurrentUser, DbSession
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import (
    AuthTokenResponse,
    UserLoginRequest,
    UserRead,
    UserRegisterRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])

DEMO_USERNAME = "demo_user"
DEMO_EMAIL = "demo@tradeflow-ai.local"


async def _ensure_demo_user(db: DbSession) -> User:
    user = await db.scalar(select(User).where(User.username == DEMO_USERNAME))
    if user is not None:
        return user

    user = User(
        username=DEMO_USERNAME,
        email=DEMO_EMAIL,
        full_name="TradeFlow Demo Account",
        hashed_password=hash_password("demo123456"),
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(payload: UserRegisterRequest, db: DbSession) -> AuthTokenResponse:
    existing = await db.scalar(
        select(User).where(
            or_(User.username == payload.username, User.email == payload.email)
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email is already registered",
        )

    user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name.strip() or payload.username,
        hashed_password=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token(subject=user.username)
    return AuthTokenResponse(
        access_token=token,
        user=UserRead.model_validate(user),
    )


@router.post("/login", response_model=AuthTokenResponse)
async def login(payload: UserLoginRequest, db: DbSession) -> AuthTokenResponse:
    identifier = payload.username.strip()
    user = await db.scalar(
        select(User).where(
            or_(User.username == identifier, User.email == identifier.lower())
        )
    )
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    token = create_access_token(subject=user.username)
    return AuthTokenResponse(
        access_token=token,
        user=UserRead.model_validate(user),
    )


@router.post("/demo-login", response_model=AuthTokenResponse)
async def demo_login(db: DbSession) -> AuthTokenResponse:
    """One-click passwordless login for demo_user so interviewers can explore seeded data."""
    user = await _ensure_demo_user(db)
    token = create_access_token(subject=user.username)
    return AuthTokenResponse(
        access_token=token,
        user=UserRead.model_validate(user),
    )


@router.get("/me", response_model=UserRead)
async def get_me(current_user: CurrentUser, db: DbSession) -> UserRead:
    user = await db.scalar(select(User).where(User.username == current_user))
    if user is None:
        if current_user == DEMO_USERNAME:
            user = await _ensure_demo_user(db)
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )
    return UserRead.model_validate(user)
