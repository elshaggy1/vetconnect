from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth import create_access_token, hash_password, verify_password
from database import get_db
from models import User
from schemas import LoginRequest, RegisterRequest, TokenResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.email == data.email))).scalar_one_or_none()
    # Mismo mensaje para usuario inexistente y clave errónea: no revela qué correos existen.
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Correo o contraseña incorrectos.")
    return TokenResponse(
        access_token=create_access_token(user.email, user.role),
        role=user.role,
        full_name=user.full_name,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Autorregistro público: siempre crea un TUTOR. Las cuentas del personal las crea administración."""
    if (await db.execute(select(User.id).where(User.email == data.email))).first():
        raise HTTPException(400, "Ya existe una cuenta con ese correo electrónico.")
    user = User(email=data.email, full_name=data.full_name.strip(), role="TUTOR",
                phone=data.phone.strip() or None, password_hash=hash_password(data.password))
    db.add(user)
    await db.commit()
    return TokenResponse(access_token=create_access_token(user.email, user.role),
                         role=user.role, full_name=user.full_name)
