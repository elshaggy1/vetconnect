"""Usuarios (CRUD) para tutores, recepcionistas y administradores.

* Recepción gestiona solo tutores (registro en mesón o por teléfono).
* Administración gestiona tutores, recepcionistas y administradores.
* Los veterinarios se gestionan en /doctors porque también tienen box y especialidad.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from auth import hash_password, require_role
from database import get_db
from models import Appointment, Pet, User
from schemas import UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/api/v1/users", tags=["users"])

MANAGEABLE = ("TUTOR", "RECEPCIONISTA", "ADMIN")


def _check_can_manage(actor: User, role: str) -> None:
    if role not in MANAGEABLE:
        raise HTTPException(400, "Los veterinarios se gestionan desde la sección de médicos.")
    if actor.role == "RECEPCIONISTA" and role != "TUTOR":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Recepción solo puede gestionar tutores.")


async def _get_target(db: AsyncSession, user_id: int, actor: User) -> User:
    target = await db.get(User, user_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario no encontrado.")
    _check_can_manage(actor, target.role)
    return target


async def _counts(db: AsyncSession, user_ids: list[int]) -> tuple[dict[int, int], dict[int, int]]:
    if not user_ids:
        return {}, {}
    pets = dict((await db.execute(
        select(Pet.tutor_id, func.count()).where(Pet.tutor_id.in_(user_ids)).group_by(Pet.tutor_id))).all())
    appts = dict((await db.execute(
        select(Appointment.tutor_id, func.count()).where(Appointment.tutor_id.in_(user_ids))
        .group_by(Appointment.tutor_id))).all())
    return pets, appts


async def _to_out(db: AsyncSession, user: User) -> UserOut:
    pets, appts = await _counts(db, [user.id])
    return UserOut(id=user.id, full_name=user.full_name, email=user.email, phone=user.phone, role=user.role,
                   pets_count=pets.get(user.id, 0), appointments_count=appts.get(user.id, 0))


@router.get("", response_model=list[UserOut])
async def list_users(
    role: str | None = Query(None, description="TUTOR, RECEPCIONISTA o ADMIN"),
    q: str | None = Query(None, description="Busca por nombre o correo"),
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(require_role("RECEPCIONISTA", "ADMIN")),
):
    query = select(User).where(User.role.in_(MANAGEABLE)).order_by(User.full_name)
    if actor.role == "RECEPCIONISTA":
        query = query.where(User.role == "TUTOR")
    elif role:
        query = query.where(User.role == role)
    if q:
        like = f"%{q.strip()}%"
        query = query.where(or_(User.full_name.ilike(like), User.email.ilike(like)))
    users = (await db.execute(query)).scalars().all()
    pets, appts = await _counts(db, [u.id for u in users])
    return [UserOut(id=u.id, full_name=u.full_name, email=u.email, phone=u.phone, role=u.role,
                    pets_count=pets.get(u.id, 0), appointments_count=appts.get(u.id, 0)) for u in users]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    data: UserCreate,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(require_role("RECEPCIONISTA", "ADMIN")),
):
    _check_can_manage(actor, data.role)
    if (await db.execute(select(User.id).where(User.email == data.email))).first():
        raise HTTPException(400, "Ya existe un usuario con ese correo electrónico.")
    user = User(email=data.email, full_name=data.full_name, role=data.role, phone=data.phone or None,
                password_hash=hash_password(data.password))
    db.add(user)
    await db.commit()
    return await _to_out(db, user)


@router.put("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: int,
    data: UserUpdate,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(require_role("RECEPCIONISTA", "ADMIN")),
):
    user = await _get_target(db, user_id, actor)
    if data.email and data.email != user.email:
        if (await db.execute(select(User.id).where(User.email == data.email))).first():
            raise HTTPException(400, "Ya existe un usuario con ese correo electrónico.")
        user.email = data.email
    if data.full_name:
        user.full_name = data.full_name
    if data.phone is not None:
        user.phone = data.phone or None
    if data.password:
        user.password_hash = hash_password(data.password)
    await db.commit()
    return await _to_out(db, user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(require_role("RECEPCIONISTA", "ADMIN")),
):
    """Elimina al usuario y sus mascotas si no tiene citas; con historial se responde 409."""
    user = await _get_target(db, user_id, actor)
    if user.id == actor.id:
        raise HTTPException(400, "No puedes eliminar tu propia cuenta.")
    if (await db.execute(select(Appointment.id).where(Appointment.tutor_id == user.id).limit(1))).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "El usuario tiene citas registradas y no puede eliminarse.")
    await db.execute(delete(Pet).where(Pet.tutor_id == user.id))
    await db.delete(user)
    await db.commit()
