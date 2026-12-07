from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models import User

from app.schemas import (
    UserCreate,
    UserLogin,
    UserResponse,
    TokenResponse,
    MessageResponse
)

from app.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

bearer_scheme = HTTPBearer(auto_error=False)


# Get currently authenticated user
def get_current_user(
    credentials: HTTPAuthorizationCredentials | None
    = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    if credentials is None:
        raise credentials_exception

    user_id = decode_access_token(
        credentials.credentials
    )

    if user_id is None:
        raise credentials_exception

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        raise credentials_exception

    return user
# ============================================================
# ADMINISTRATOR AUTHORIZATION
# ============================================================

def require_admin(
    current_user: User = Depends(get_current_user)
) -> User:

    if current_user.role != "admin":

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges are required."
        )

    return current_user

# 1. Signup API
@router.post(
    "/signup",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def signup(
    data: UserCreate,
    db: Session = Depends(get_db)
):
    email = data.email.lower()
    full_name = data.full_name.strip()

    if len(full_name) < 2:
        raise HTTPException(
            status_code=422,
            detail="Please enter a valid full name"
        )

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered"
        )

    user = User(
        full_name=full_name,
        email=email,
        hashed_password=hash_password(data.password),
        is_active=True,
        role="user"
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Unable to register this email"
        )

    return user


# 2. Signin API
@router.post(
    "/signin",
    response_model=TokenResponse
)
def signin(
    data: UserLogin,
    db: Session = Depends(get_db)
):
    user = db.scalar(
        select(User).where(
            User.email == data.email.lower()
        )
    )

    if (
        user is None
        or not verify_password(
            data.password,
            user.hashed_password
        )
        or not user.is_active
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    access_token = create_access_token(user.id)

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# 3. Current User API
# 3. Current User API
@router.get(
    "/me",
    response_model=UserResponse
)
def get_profile(
    current_user: User = Depends(get_current_user)
):
    return current_user


# 4. Logout API
@router.post(
    "/logout",
    response_model=MessageResponse
)
def logout(
    current_user: User = Depends(get_current_user)
):
    return {
        "message": "Remove the access token from your client"
    }