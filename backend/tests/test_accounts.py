"""Autorregistro de tutores, edición de "Mi cuenta" y eliminación de tutores por el personal."""
import pytest
from sqlalchemy import func, select

from models import Appointment, MedicalRecord, Pet
from tests.conftest import VALID_RECORD, TestSession

pytestmark = pytest.mark.integration

ADMIN, RECEP, VET = "admin@vetconnect.cl", "recepcion@vetconnect.cl", "vet@vetconnect.cl"
NEW = {"full_name": "Ana Torres", "email": "ana.torres@correo.cl", "password": "Clave123", "phone": "+56 9 1234 5678"}


async def register(client, **extra):
    return await client.post("/api/v1/auth/register", json={**NEW, **extra})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


async def test_register_creates_tutor_and_logs_in(client):
    r = await register(client, role="ADMIN")  # el rol enviado se ignora
    assert r.status_code == 201
    assert r.json()["role"] == "TUTOR"
    me = await client.get("/api/v1/users/me", headers=bearer(r.json()["access_token"]))
    assert me.json()["email"] == NEW["email"] and me.json()["phone"] == NEW["phone"]
    login = await client.post("/api/v1/auth/login", json={"email": NEW["email"], "password": NEW["password"]})
    assert login.status_code == 200 and login.json()["role"] == "TUTOR"


async def test_register_rejects_duplicate_email_and_short_password(client):
    assert (await register(client, email="tutor@vetconnect.cl")).status_code == 400
    assert (await register(client, password="123")).status_code == 422


async def test_tutor_edits_name_and_phone_without_password(client):
    token = (await register(client)).json()["access_token"]
    r = await client.put("/api/v1/users/me", headers=bearer(token), json={"full_name": "Ana María Torres", "phone": ""})
    assert r.status_code == 200
    assert r.json()["full_name"] == "Ana María Torres" and r.json()["phone"] is None
    assert r.json()["access_token"] is None  # el correo no cambió: el token sigue sirviendo


async def test_changing_email_requires_current_password_and_issues_new_token(client):
    old = (await register(client)).json()["access_token"]
    no_pass = await client.put("/api/v1/users/me", headers=bearer(old), json={"email": "ana@nuevo.cl"})
    assert no_pass.status_code == 400
    r = await client.put("/api/v1/users/me", headers=bearer(old),
                         json={"email": "ana@nuevo.cl", "current_password": NEW["password"]})
    assert r.status_code == 200 and r.json()["email"] == "ana@nuevo.cl"
    assert (await client.get("/api/v1/users/me", headers=bearer(r.json()["access_token"]))).status_code == 200
    assert (await client.get("/api/v1/users/me", headers=bearer(old))).status_code == 401
    taken = await client.put("/api/v1/users/me", headers=bearer(r.json()["access_token"]),
                             json={"email": "tutor@vetconnect.cl", "current_password": NEW["password"]})
    assert taken.status_code == 400


async def test_changing_password_requires_current_password(client):
    token = (await register(client)).json()["access_token"]
    wrong = await client.put("/api/v1/users/me", headers=bearer(token),
                             json={"new_password": "Nueva456", "current_password": "otra"})
    assert wrong.status_code == 400
    ok = await client.put("/api/v1/users/me", headers=bearer(token),
                          json={"new_password": "Nueva456", "current_password": NEW["password"]})
    assert ok.status_code == 200
    login = await client.post("/api/v1/auth/login", json={"email": NEW["email"], "password": "Nueva456"})
    assert login.status_code == 200


async def test_staff_edits_self_registered_tutor(client, login):
    await register(client)
    recep = await login(RECEP)
    tutor = next(u for u in (await client.get("/api/v1/users", params={"q": "ana"}, headers=recep)).json())
    r = await client.put(f"/api/v1/users/{tutor['id']}", headers=recep, json={"phone": "+56 9 0000 0000"})
    assert r.status_code == 200 and r.json()["phone"] == "+56 9 0000 0000"


@pytest.mark.parametrize("staff", [RECEP, ADMIN])
async def test_staff_deletes_tutor_with_history(client, login, make_appointment, staff):
    token = (await register(client)).json()["access_token"]
    pet = await client.post("/api/v1/pets", headers=bearer(token), json={"name": "Luna", "species": "Felino"})
    appt = await make_appointment(tutor_email=NEW["email"], pet_id=pet.json()["id"])
    await client.put(f"/api/v1/medical-records/{appt}", json=VALID_RECORD, headers=await login(VET))

    headers = await login(staff)
    tutor = next(u for u in (await client.get("/api/v1/users", params={"q": "ana"}, headers=headers)).json())
    assert (tutor["pets_count"], tutor["appointments_count"]) == (1, 1)
    assert (await client.delete(f"/api/v1/users/{tutor['id']}", headers=headers)).status_code == 204

    async with TestSession() as db:
        assert (await db.execute(select(func.count()).select_from(Appointment).where(Appointment.id == appt))).scalar() == 0
        assert (await db.execute(select(func.count()).select_from(MedicalRecord))).scalar() == 0
        assert (await db.execute(select(func.count()).select_from(Pet).where(Pet.name == "Luna"))).scalar() == 0
    login_again = await client.post("/api/v1/auth/login", json={"email": NEW["email"], "password": NEW["password"]})
    assert login_again.status_code == 401


async def test_tutor_cannot_delete_accounts(client, login):
    await register(client)
    admin = await login(ADMIN)
    tutor = next(u for u in (await client.get("/api/v1/users", params={"q": "ana"}, headers=admin)).json())
    assert (await client.delete(f"/api/v1/users/{tutor['id']}", headers=await login("tutor@vetconnect.cl"))).status_code == 403
