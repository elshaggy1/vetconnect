"""CRUD completo para la demostración: mascotas, usuarios, reserva desde recepción y eliminaciones."""
from datetime import timedelta

import pytest

from tests.conftest import VALID_RECORD, doctor_id_of, future_slot

pytestmark = pytest.mark.integration

ADMIN, RECEP, VET = "admin@vetconnect.cl", "recepcion@vetconnect.cl", "vet@vetconnect.cl"
TUTOR, TUTOR2 = "tutor@vetconnect.cl", "tutor2@vetconnect.cl"
PET = {"name": "Toby", "species": "Canino", "breed": "Beagle", "birth_year": 2020}


def iso(start):
    return {"start_time": start.isoformat(), "end_time": (start + timedelta(minutes=30)).isoformat()}


async def tutor_id_of(client, headers, email):
    users = (await client.get("/api/v1/users", params={"q": email}, headers=headers)).json()
    return next(u["id"] for u in users if u["email"] == email)


# ---------- mascotas ----------

async def test_tutor_pet_crud(client, login):
    headers = await login(TUTOR)

    created = await client.post("/api/v1/pets", json=PET, headers=headers)
    assert created.status_code == 201, created.text
    pet = created.json()
    assert pet["name"] == "Toby" and pet["tutor_name"] == "Camila Rojas (tutora)"

    listed = (await client.get("/api/v1/pets", headers=headers)).json()
    assert [p["id"] for p in listed] == [pet["id"]]

    updated = await client.put(f"/api/v1/pets/{pet['id']}", json={"name": "Toby Jr.", "breed": None}, headers=headers)
    assert updated.status_code == 200
    assert updated.json()["name"] == "Toby Jr." and updated.json()["breed"] is None

    assert (await client.delete(f"/api/v1/pets/{pet['id']}", headers=headers)).status_code == 204
    assert (await client.get("/api/v1/pets", headers=headers)).json() == []


async def test_tutor_cannot_touch_foreign_pet(client, login):
    other = (await client.post("/api/v1/pets", json=PET, headers=await login(TUTOR2))).json()
    headers = await login(TUTOR)

    assert (await client.put(f"/api/v1/pets/{other['id']}", json={"name": "X"}, headers=headers)).status_code == 403
    assert (await client.delete(f"/api/v1/pets/{other['id']}", headers=headers)).status_code == 403
    assert (await client.get("/api/v1/pets", headers=headers)).json() == []


async def test_reception_creates_pet_for_tutor_and_pet_with_history_is_kept(client, login, make_appointment):
    recep = await login(RECEP)
    tutor_id = await tutor_id_of(client, recep, TUTOR)
    assert (await client.post("/api/v1/pets", json=PET, headers=recep)).status_code == 400  # falta tutor

    pet = (await client.post("/api/v1/pets", json={**PET, "tutor_id": tutor_id}, headers=recep)).json()
    await make_appointment(pet_id=pet["id"])

    r = await client.delete(f"/api/v1/pets/{pet['id']}", headers=recep)
    assert r.status_code == 409


# ---------- usuarios ----------

async def test_reception_registers_edits_and_deletes_tutor(client, login):
    recep = await login(RECEP)
    new = {"full_name": "Juan Pérez", "email": "juan.perez@correo.cl", "password": "Clave123", "phone": "+56 9 1234"}

    created = await client.post("/api/v1/users", json=new, headers=recep)
    assert created.status_code == 201, created.text
    user = created.json()
    assert user["role"] == "TUTOR"

    login_r = await client.post("/api/v1/auth/login", json={"email": new["email"], "password": new["password"]})
    assert login_r.status_code == 200 and login_r.json()["role"] == "TUTOR"

    edited = await client.put(f"/api/v1/users/{user['id']}", json={"phone": "+56 9 9999"}, headers=recep)
    assert edited.json()["phone"] == "+56 9 9999"

    assert (await client.delete(f"/api/v1/users/{user['id']}", headers=recep)).status_code == 204
    found = (await client.get("/api/v1/users", params={"q": "juan.perez"}, headers=recep)).json()
    assert found == []


async def test_reception_only_manages_tutors(client, login):
    recep = await login(RECEP)
    r = await client.post("/api/v1/users", headers=recep, json={
        "full_name": "Nueva Recepción", "email": "rec2@vetconnect.cl", "password": "Clave123", "role": "RECEPCIONISTA"})
    assert r.status_code == 403
    assert all(u["role"] == "TUTOR" for u in (await client.get("/api/v1/users", headers=recep)).json())


async def test_admin_creates_receptionist_and_tutor_permissions(client, login):
    r = await client.post("/api/v1/users", headers=await login(ADMIN), json={
        "full_name": "Nueva Recepción", "email": "rec2@vetconnect.cl", "password": "Clave123", "role": "RECEPCIONISTA"})
    assert r.status_code == 201
    assert (await client.get("/api/v1/users", headers=await login(TUTOR))).status_code == 403


async def test_user_with_appointments_cannot_be_deleted(client, login, make_appointment):
    await make_appointment()
    admin = await login(ADMIN)
    tutor_id = await tutor_id_of(client, admin, TUTOR)
    assert (await client.delete(f"/api/v1/users/{tutor_id}", headers=admin)).status_code == 409


async def test_duplicate_email_is_rejected(client, login):
    r = await client.post("/api/v1/users", headers=await login(RECEP), json={
        "full_name": "Duplicado", "email": TUTOR, "password": "Clave123"})
    assert r.status_code == 400


# ---------- reserva desde recepción con mascota ----------

async def test_reception_books_for_tutor_with_pet(client, login):
    recep = await login(RECEP)
    tutor_id = await tutor_id_of(client, recep, TUTOR)
    pet = (await client.post("/api/v1/pets", json={**PET, "tutor_id": tutor_id}, headers=recep)).json()
    start, _ = future_slot(days_ahead=8, hour=11)
    payload = {"doctor_id": await doctor_id_of(VET), "tutor_id": tutor_id, "pet_id": pet["id"], **iso(start)}

    r = await client.post("/api/v1/appointments/reserve", json=payload, headers=recep)
    assert r.status_code == 201, r.text
    assert r.json()["tutor_id"] == tutor_id and r.json()["pet_id"] == pet["id"]

    mine = (await client.get("/api/v1/appointments/my", headers=await login(TUTOR))).json()
    assert mine[0]["pet_name"] == "Toby"
    agenda = (await client.get("/api/v1/appointments/agenda", headers=recep)).json()
    assert next(a for a in agenda if a["id"] == r.json()["id"])["pet_species"] == "Canino"


async def test_reception_must_indicate_tutor_and_pet_must_match(client, login):
    recep = await login(RECEP)
    start, _ = future_slot(days_ahead=8, hour=12)
    base = {"doctor_id": await doctor_id_of(VET), **iso(start)}
    assert (await client.post("/api/v1/appointments/reserve", json=base, headers=recep)).status_code == 400

    foreign = (await client.post("/api/v1/pets", json=PET, headers=await login(TUTOR2))).json()
    r = await client.post("/api/v1/appointments/reserve", json={**base, "pet_id": foreign["id"]},
                          headers=await login(TUTOR))
    assert r.status_code == 404


# ---------- eliminaciones ----------

async def test_reception_deletes_appointment_without_record(client, login, make_appointment):
    appt = await make_appointment()
    recep = await login(RECEP)
    assert (await client.delete(f"/api/v1/appointments/{appt}", headers=recep)).status_code == 204
    agenda = (await client.get("/api/v1/appointments/agenda", headers=recep)).json()
    assert all(a["id"] != appt for a in agenda)


async def test_appointment_with_record_and_tutor_delete_are_blocked(client, login, make_appointment):
    appt = await make_appointment()
    await client.put(f"/api/v1/medical-records/{appt}", json=VALID_RECORD, headers=await login(VET))
    assert (await client.delete(f"/api/v1/appointments/{appt}", headers=await login(RECEP))).status_code == 409
    assert (await client.delete(f"/api/v1/appointments/{appt}", headers=await login(TUTOR))).status_code == 403


async def test_admin_deletes_doctor_without_appointments_only(client, login, make_appointment):
    admin = await login(ADMIN)
    created = (await client.post("/api/v1/doctors", headers=admin, json={
        "full_name": "Dr. Temporal", "specialty": "Dermatología", "email": "temporal@vetconnect.cl",
        "password": "Clave123", "box_number": 9})).json()
    assert (await client.delete(f"/api/v1/doctors/{created['id']}", headers=admin)).status_code == 204
    assert all(d["id"] != created["id"] for d in (await client.get("/api/v1/doctors")).json())

    await make_appointment()
    busy = await doctor_id_of(VET)
    assert (await client.delete(f"/api/v1/doctors/{busy}", headers=admin)).status_code == 409
