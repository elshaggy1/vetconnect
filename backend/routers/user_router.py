"""Usuarios (CRUD) para tutores, recepcionistas y administradores.

* Recepción gestiona solo tutores (registro en mesón o por teléfono).
* Administración gestiona tutores, recepcionistas y administradores.
* Los veterinarios se gestionan en /doctors porque también tienen box y especialidad.
* /me: cada usuario edita sus propios datos (los tutores, desde "Mi cuenta").
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from auth import create_access_token, get_current_user, hash_password, require_role, verify_password
from database import get_db
from models import Appointment, MedicalRecord, Pet, User
from schemas import ProfileOut, ProfileUpdate, UserCreate, UserOut, UserUpdate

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


def _profile(user: User, token: str | None = None) -> ProfileOut:
    return ProfileOut(id=user.id, full_name=user.full_name, email=user.email, phone=user.phone,
                      role=user.role, access_token=token)


@router.get("/me", response_model=ProfileOut)
async def get_me(user: User = Depends(get_current_user)):
    return _profile(user)


@router.put("/me", response_model=ProfileOut)
async def update_me(data: ProfileUpdate, db: AsyncSession = Depends(get_db),
                    user: User = Depends(get_current_user)):
    """Cambiar correo o contraseña exige la contraseña actual, para que una sesión abierta
    en un equipo ajeno no permita apropiarse de la cuenta."""
    email_changes = data.email is not None and data.email != user.email
    if (email_changes or data.new_password) and not (
        data.current_password and verify_password(data.current_password, user.password_hash)
    ):
        raise HTTPException(400, "La contraseña actual no es correcta.")
    if email_changes:
        if (await db.execute(select(User.id).where(User.email == data.email))).first():
            raise HTTPException(400, "Ya existe una cuenta con ese correo electrónico.")
        user.email = data.email
    if data.full_name:
        user.full_name = data.full_name.strip()
    if data.phone is not None:
        user.phone = data.phone.strip() or None
    if data.new_password:
        user.password_hash = hash_password(data.new_password)
    await db.commit()
    return _profile(user, create_access_token(user.email, user.role) if email_changes else None)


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
    """Un tutor se elimina junto con sus mascotas, citas y fichas clínicas (el frontend lo advierte).
    Las cuentas del personal no tienen citas propias y se eliminan directamente."""
    user = await _get_target(db, user_id, actor)
    if user.id == actor.id:
        raise HTTPException(400, "No puedes eliminar tu propia cuenta.")
    appt_ids = select(Appointment.id).where(Appointment.tutor_id == user.id)
    await db.execute(delete(MedicalRecord).where(MedicalRecord.appointment_id.in_(appt_ids)))
    await db.execute(delete(Appointment).where(Appointment.tutor_id == user.id))
    await db.execute(delete(Pet).where(Pet.tutor_id == user.id))
    await db.delete(user)
    await db.commit()
