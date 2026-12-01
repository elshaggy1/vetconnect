"""Mascotas (CRUD). El tutor gestiona las suyas; recepción y administración, las de cualquier tutor."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from auth import require_role
from database import get_db
from models import Appointment, Pet, User
from schemas import PetCreate, PetOut, PetUpdate

router = APIRouter(prefix="/api/v1/pets", tags=["pets"])

STAFF = ("RECEPCIONISTA", "ADMIN")


def _to_out(pet: Pet) -> PetOut:
    return PetOut(
        id=pet.id, tutor_id=pet.tutor_id, tutor_name=pet.tutor.full_name, name=pet.name,
        species=pet.species, breed=pet.breed, birth_year=pet.birth_year,
    )


async def _get_allowed(db: AsyncSession, pet_id: int, user: User) -> Pet:
    pet = (await db.execute(select(Pet).where(Pet.id == pet_id))).unique().scalar_one_or_none()
    if pet is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mascota no encontrada.")
    if user.role == "TUTOR" and pet.tutor_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Esta mascota no te pertenece.")
    return pet


@router.get("", response_model=list[PetOut])
async def list_pets(
    tutor_id: int | None = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("TUTOR", *STAFF, "VETERINARIO")),
):
    """Un tutor ve solo sus mascotas; el personal puede filtrar por tutor."""
    query = select(Pet).order_by(Pet.name)
    if user.role == "TUTOR":
        query = query.where(Pet.tutor_id == user.id)
    elif tutor_id is not None:
        query = query.where(Pet.tutor_id == tutor_id)
    return [_to_out(p) for p in (await db.execute(query)).unique().scalars().all()]


@router.post("", response_model=PetOut, status_code=status.HTTP_201_CREATED)
async def create_pet(
    data: PetCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("TUTOR", *STAFF)),
):
    tutor_id = user.id if user.role == "TUTOR" else data.tutor_id
    if tutor_id is None:
        raise HTTPException(400, "Indica el tutor de la mascota.")
    tutor = await db.get(User, tutor_id)
    if tutor is None or tutor.role != "TUTOR":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "El tutor no existe.")
    pet = Pet(tutor_id=tutor_id, **data.model_dump(exclude={"tutor_id"}))
    db.add(pet)
    await db.commit()
    return _to_out(await _get_allowed(db, pet.id, user))


@router.put("/{pet_id}", response_model=PetOut)
async def update_pet(
    pet_id: int,
    data: PetUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("TUTOR", *STAFF)),
):
    pet = await _get_allowed(db, pet_id, user)
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is not None or key in ("breed", "birth_year"):
            setattr(pet, key, value)
    await db.commit()
    return _to_out(pet)


@router.delete("/{pet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_pet(
    pet_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("TUTOR", *STAFF)),
):
    """Solo se elimina si no tiene citas: el historial clínico debe conservarse."""
    pet = await _get_allowed(db, pet_id, user)
    if (await db.execute(select(exists().where(Appointment.pet_id == pet.id)))).scalar():
        raise HTTPException(status.HTTP_409_CONFLICT, "La mascota tiene citas registradas y no puede eliminarse.")
    await db.delete(pet)
    await db.commit()
