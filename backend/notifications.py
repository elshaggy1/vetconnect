"""Servicio de notificaciones por correo para VetConnect Maule (VET-15).

Envía correo de confirmación al tutor al crear una cita, programa recordatorios 24h antes,
y siempre registra en consola (para demo en vivo) y mantiene una lista en memoria.

Proveedor de correo, en orden: API HTTP de Brevo (BREVO_API_KEY, usada en Render, cuyo plan
gratuito no permite SMTP saliente), SMTP (SMTP_*, p. ej. Gmail en local) o modo demo.
"""
import asyncio
import os
from datetime import datetime, timedelta
from email.message import EmailMessage
import ssl
from smtplib import SMTP, SMTP_SSL, SMTPException
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

import httpx

from database import SessionLocal
from models import Appointment

CLINIC_TZ = ZoneInfo("America/Santiago")

# Bandeja en memoria: se pierde al reiniciar el proceso (por eso la API corre con un solo worker).
SENT_NOTIFICATIONS: List[Dict[str, Any]] = []

# Sesión para revisar la cita antes del recordatorio; las pruebas la apuntan a su propia base.
session_factory = SessionLocal

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
SMTP_FROM = os.getenv("SMTP_FROM", "vetconnect@vetconnect.cl")

BREVO_API_KEY = os.getenv("BREVO_API_KEY")
BREVO_URL = "https://api.brevo.com/v3/smtp/email"
# Brevo solo acepta remitentes verificados en la cuenta (Senders & IP).
MAIL_FROM = os.getenv("MAIL_FROM") or SMTP_FROM
MAIL_FROM_NAME = os.getenv("MAIL_FROM_NAME", "VetConnect Maule")


def _log_and_store(event_type: str, message: str, metadata: Dict[str, Any] | None = None):
    """Registra la notificación en consola (visible para demo) y en memoria."""
    timestamp = datetime.now(CLINIC_TZ).isoformat()
    log_entry = {
        "timestamp": timestamp,
        "event_type": event_type,
        "message": message,
        "metadata": metadata or {},
    }
    SENT_NOTIFICATIONS.append(log_entry)

    emoji = {"confirmation": "✅", "reminder": "⏰", "error": "❌"}.get(event_type, "📧")
    print(f"\n{emoji} NOTIFICACIÓN: {event_type.upper()}")
    print(f"   Mensaje: {message}")
    print(f"   Timestamp: {timestamp}")
    if metadata:
        print(f"   Metadatos: {metadata}")
    print("-" * 60)


def _send_email(to: str, subject: str, body: str) -> bool:
    return _send_brevo_email(to, subject, body) if BREVO_API_KEY else _send_smtp_email(to, subject, body)


def _send_brevo_email(to: str, subject: str, body: str) -> bool:
    """Envía por la API transaccional de Brevo (HTTPS, puerto 443)."""
    try:
        r = httpx.post(
            BREVO_URL,
            headers={"api-key": BREVO_API_KEY, "accept": "application/json"},
            json={
                "sender": {"name": MAIL_FROM_NAME, "email": MAIL_FROM},
                "to": [{"email": to}],
                "subject": subject,
                "textContent": body,
            },
            timeout=10,
        )
    except httpx.HTTPError as e:
        _log_and_store("email_error", f"Error de red con Brevo al enviar a {to}: {e}", {"to": to, "error": str(e)})
        return False
    if r.status_code >= 300:
        _log_and_store(
            "email_error",
            f"Brevo rechazó el correo a {to} (HTTP {r.status_code})",
            {"to": to, "status": r.status_code, "error": r.text[:300]},
        )
        return False
    _log_and_store("email_sent", f"Correo enviado a {to} (Brevo)", {"to": to, "subject": subject})
    return True


def _send_smtp_email(to: str, subject: str, body: str) -> bool:
    """Envía correo usando SMTP si las credenciales están presentes.
    Retorna True si se envió o si SMTP está deshabilitado (modo demo),
    False si ocurre un error.
    """
    if not SMTP_HOST or not SMTP_USER or not SMTP_PASSWORD:
        # Sin credenciales SMTP: modo demo, solo consola y bandeja.
        _log_and_store(
            "demo_mode_skipped",
            f"SMTP no configurado — correo no enviado a {to}",
            {"to": to, "subject": subject, "body_preview": body[:200]},
        )
        return True

    try:
        msg = EmailMessage()
        msg["From"] = SMTP_FROM
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)

        if SMTP_PORT == 465:
            # Puerto 465: TLS implícito (la conexión nace cifrada). Aquí NO se usa starttls().
            with SMTP_SSL(
                host=SMTP_HOST, port=SMTP_PORT, timeout=10, context=ssl.create_default_context()
            ) as server:
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.send_message(msg)
        else:
            # Puerto 587 (por defecto): conexión en claro que se eleva con STARTTLS.
            with SMTP(host=SMTP_HOST, port=SMTP_PORT, timeout=10) as server:
                server.starttls()
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.send_message(msg)

        _log_and_store(
            "smtp_sent",
            f"Correo enviado a {to}",
            {"to": to, "subject": subject},
        )
        return True
    except (SMTPException, OSError) as e:
        _log_and_store(
            "smtp_error",
            f"Error SMTP al enviar a {to}: {e}",
            {"to": to, "error": str(e)},
        )
        return False


async def send_confirmation_email(tutor_email: str, tutor_name: str, appointment: Dict[str, Any]) -> bool:
    """Envía correo de confirmación inmediato al tutor (VET-15)."""
    subject = "✅ Confirmación de reserva - VetConnect Maule"

    body = f"""Hola {tutor_name},

¡Tu reserva en VetConnect Maule ha sido confirmada!

📅 Detalles de la cita:
   • Médico: Dr(a). {appointment['doctor_name']} (Box {appointment['doctor_box']})
   • Fecha: {appointment['start_time'].strftime('%Y-%m-%d')}
   • Hora: {appointment['start_time'].strftime('%H:%M')} - {appointment['end_time'].strftime('%H:%M')}
   • Estado: {appointment['status']}

📍 Clínica Veterinaria San Francisco - Talca

Recuerda llegar 5 minutos antes.

Si necesitas cancelar o reprogramar, visita tu panel de citas.

¡Gracias por confiar en VetConnect!

Saludos cordiales,
Equipo VetConnect Maule
"""

    return await asyncio.to_thread(_send_email, tutor_email, subject, body)


async def schedule_24h_reminder(appointment: Dict[str, Any]) -> bool:
    """Programa recordatorio automático 24 horas antes de la cita en zona horaria local (VET-15)."""
    try:
        start_time = appointment['start_time']
        if start_time.tzinfo is None:
            now_clinic = datetime.now(CLINIC_TZ).replace(tzinfo=None)
        else:
            now_clinic = datetime.now(CLINIC_TZ)

        reminder_time = start_time - timedelta(hours=24)

        # Margen de 5 segundos para evitar desfases por tiempos de ejecución en pruebas
        if reminder_time >= now_clinic - timedelta(seconds=5):
            asyncio.create_task(_send_reminder_at_time(reminder_time, appointment))
            _log_and_store(
                "reminder_scheduled",
                f"Recordatorio programado para {reminder_time.isoformat()}",
                {
                    "appointment_id": appointment['id'],
                    "scheduled_for": reminder_time.isoformat(),
                    "tutor_email": appointment['tutor_email'],
                },
            )
            return True
        else:
            _log_and_store(
                "reminder_skipped",
                f"Recordatorio omitido — ya pasó la fecha de envío {reminder_time.isoformat()}",
                {"appointment_id": appointment['id']},
            )
            return False
    except Exception as e:
        _log_and_store(
            "reminder_error",
            f"Error al programar recordatorio: {e}",
            {"appointment_id": appointment.get('id'), "error": str(e)},
        )
        return False


async def _appointment_still_due(appointment: Dict[str, Any]) -> bool:
    """Entre la reserva y el recordatorio la cita pudo cancelarse, reprogramarse o eliminarse
    (también al eliminar al tutor). Solo se avisa si sigue confirmada y a la misma hora."""
    async with session_factory() as db:
        current = await db.get(Appointment, appointment["id"])
    return (
        current is not None
        and current.status == "CONFIRMED"
        and current.start_time == appointment["start_time"]
    )


async def _send_reminder_at_time(reminder_time: datetime, appointment: Dict[str, Any]) -> None:
    """Envía el correo de recordatorio a la hora programada en hora de la clínica."""
    try:
        if reminder_time.tzinfo is None:
            now_clinic = datetime.now(CLINIC_TZ).replace(tzinfo=None)
        else:
            now_clinic = datetime.now(CLINIC_TZ)

        delay = (reminder_time - now_clinic).total_seconds()
        # Espera real hasta la hora programada. Las pruebas reemplazan esta función
        # (fixture reminders_spy), por eso no hace falta acotar la espera aquí.
        if delay > 0:
            await asyncio.sleep(delay)

        if not await _appointment_still_due(appointment):
            _log_and_store(
                "reminder_cancelled",
                "Recordatorio omitido: la cita fue cancelada, reprogramada o eliminada",
                {"appointment_id": appointment["id"], "tutor_email": appointment["tutor_email"]},
            )
            return

        subject = "⏰ Recordatorio: tu cita es mañana"
        body = f"""Hola {appointment['tutor_name']},

Te recordamos que mañana tienes una cita en VetConnect Maule.

📅 Detalles de la cita:
   • Médico: Dr(a). {appointment['doctor_name']} (Box {appointment['doctor_box']})
   • Fecha: {appointment['start_time'].strftime('%Y-%m-%d')}
   • Hora: {appointment['start_time'].strftime('%H:%M')} - {appointment['end_time'].strftime('%H:%M')}
   • Estado actual: {appointment['status']}

📍 Clínica Veterinaria San Francisco - Talca

Si necesitas modificar tu reserva, puedes hacerlo hasta 2 horas antes.

¡Te esperamos!

Saludos,
Equipo VetConnect Maule
"""
        await asyncio.to_thread(_send_email, appointment['tutor_email'], subject, body)
    except Exception as e:
        _log_and_store(
            "reminder_send_error",
            f"Error al enviar recordatorio: {e}",
            {"appointment_id": appointment.get("id"), "error": str(e)},
        )