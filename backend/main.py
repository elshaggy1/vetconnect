"""VetConnect Maule · API de agendamiento y ficha clínica. Ejecutar: uvicorn main:app --reload"""
import os

from dotenv import load_dotenv

# Debe ir antes de importar módulos que leen variables de entorno (database, auth, notifications).
if not os.getenv("VETCONNECT_SKIP_DOTENV"):
    load_dotenv()

from contextlib import asynccontextmanager  # noqa: E402

from fastapi import Depends, FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

import models  # noqa: E402,F401 (registra las tablas en Base.metadata)
from database import Base, engine, get_db  # noqa: E402
from routers import (  # noqa: E402
    appointment_router,
    auth_router,
    doctor_router,
    medical_record_router,
    pet_router,
    stats_router,
    user_router,
)

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:4200").split(",") if o.strip()]


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
        await conn.run_sync(Base.metadata.create_all)
        # create_all no altera tablas existentes: agrega la columna a bases creadas antes de pets.
        await conn.execute(text(
            "ALTER TABLE appointments ADD COLUMN IF NOT EXISTS pet_id INTEGER REFERENCES pets(id)"
        ))
    yield
    await engine.dispose()


app = FastAPI(title="VetConnect Maule", version="1.3.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (auth_router, doctor_router, appointment_router, medical_record_router, stats_router,
               pet_router, user_router):
    app.include_router(module.router)


@app.api_route("/health", methods=["GET", "HEAD"], tags=["health"])
async def health(db: AsyncSession = Depends(get_db)):
    """Chequeo de API y BD para docker-compose y Render. Acepta HEAD porque el plan gratuito de
    UptimeRobot consulta con ese método; esa consulta periódica mantiene despierto el servicio."""
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}
