"""Seguimiento interno, credenciales y mantenimiento del directorio."""
import secrets
import time
import re
from urllib.parse import urlparse
from flask import Blueprint, g, request, session
from .database import query, transaction
from .passwords import hash_password, verify_password
from .security import protected, case_worker, require_user, report_access, data, text, fail, digest, audit

improvements = Blueprint("improvements", __name__)


@improvements.patch("/admin/directory/<int:institution_id>")
@protected
def directory_update(institution_id):
    payload = data()
    fields = {key: text(payload.get(key), limit) for key, limit in [("name", 160), ("phone", 40), ("region", 100), ("service", 500), ("source_url", 600), ("address", 500)]}
    if not all(fields[key] for key in ("name", "region", "service", "source_url")) or not (fields["phone"] or fields["address"]):
        fail(422, "Completa nombre, región, servicio, fuente y teléfono o dirección.")
    url = urlparse(fields["source_url"])
    if url.scheme != "https" or not url.hostname or (fields["phone"] and not re.fullmatch(r"[+0-9 ()-]{3,40}", fields["phone"])):
        fail(422, "Revisa el teléfono y la fuente HTTPS.")
    with transaction():
        if not query("SELECT id FROM instituciones WHERE id=? FOR UPDATE", [institution_id], one=True):
            fail(404, "Institución no encontrada.")
        query("UPDATE instituciones SET name=?,phone=?,region=?,service=?,source_url=?,address=?,verified_at=CURDATE() WHERE id=?", [*fields.values(), institution_id], write=True)
        audit("Directorio actualizado", institution_id)
    return {"ok": True}


def notify(user_id, report_id, message):
    if user_id:
        query("INSERT INTO notificaciones(user_id,report_id,message) VALUES(?,?,?)", [user_id, report_id, message], write=True)


def notify_managers(report_id, message):
    for user in query("SELECT id FROM usuarios WHERE role IN ('admin','moderador') AND active=1"):
        notify(user["id"], report_id, message)


def valid_password(value):
    return isinstance(value, str) and 12 <= len(value) <= 128


def check_attempts(key):
    """Limita verificación de credenciales sin registrar secretos."""
    now = int(time.time())
    bucket = digest(key)
    with transaction():
        query("INSERT IGNORE INTO limites_acceso(bucket,attempts,window_start) VALUES(?,0,?)", [bucket, now], write=True)
        row = query("SELECT * FROM limites_acceso WHERE bucket=? FOR UPDATE", [bucket], one=True)
        if row["window_start"] > now - 900 and row["attempts"] >= 8:
            fail(429, "Demasiados intentos. Espera 15 minutos.")
        attempts = row["attempts"] + 1 if row["window_start"] > now - 900 else 1
        query("UPDATE limites_acceso SET attempts=?,window_start=? WHERE bucket=?", [attempts, row["window_start"] if attempts > 1 else now, bucket], write=True)


@improvements.post("/profile/password")
def change_password():
    user = require_user()
    payload = data()
    if not valid_password(payload.get("password")):
        fail(422, "Usa una contraseña de 12 a 128 caracteres.")
    check_attempts("password:" + str(user["id"]))
    with transaction():
        row = query("SELECT password_hash FROM usuarios WHERE id=? FOR UPDATE", [user["id"]], one=True)
        old = payload.get("current_password")
        if not isinstance(old, str) or len(old) > 200 or not verify_password(row["password_hash"], old):
            fail(403, "La contraseña actual es incorrecta.")
        if old == payload["password"]:
            fail(422, "Elige una contraseña distinta de la actual.")
        query("UPDATE usuarios SET password_hash=? WHERE id=?", [hash_password(payload["password"]), user["id"]], write=True)
        query("DELETE FROM sesiones WHERE user_id=?", [user["id"]], write=True)
        query("DELETE FROM recuperaciones_acceso WHERE user_id=?", [user["id"]], write=True)
        notify(user["id"], None, "Se cambió la contraseña de tu cuenta.")
    session.pop("sid", None)
    return {"ok": True}


@improvements.post("/admin/users/<int:user_id>/recovery")
@protected
def recovery_issue(user_id):
    if g.user["role"] != "admin":
        fail(403, "Solo administración puede emitir códigos de recuperación.")
    payload = data()
    check_attempts("recovery-admin:" + str(g.user["id"]))
    current = payload.get("current_password")
    row = query("SELECT password_hash FROM usuarios WHERE id=?", [g.user["id"]], one=True)
    if not isinstance(current, str) or len(current) > 200 or not verify_password(row["password_hash"], current):
        fail(403, "La contraseña del administrador es incorrecta.")
    token = secrets.token_urlsafe(32)
    with transaction():
        target = query("SELECT id FROM usuarios WHERE id=? AND active=1 FOR UPDATE", [user_id], one=True)
        if not target:
            fail(404, "Cuenta activa no encontrada.")
        query("DELETE FROM recuperaciones_acceso WHERE user_id=?", [user_id], write=True)
        query("INSERT INTO recuperaciones_acceso(token_hash,user_id,expires_at) VALUES(?,?,?)", [digest(token), user_id, int(time.time()) + 1800], write=True)
        audit("Código de recuperación emitido", user_id)
    return {"code": token, "expires_in_minutes": 30}, 201


@improvements.post("/password/recover")
def recover_password():
    payload = data()
    code = text(payload.get("code"), 100)
    if not valid_password(payload.get("password")):
        fail(422, "Usa una contraseña de 12 a 128 caracteres.")
    check_attempts("recovery:" + (request.remote_addr or "local"))
    with transaction():
        row = query("SELECT r.* FROM recuperaciones_acceso r JOIN usuarios u ON u.id=r.user_id WHERE r.token_hash=? AND u.active=1 FOR UPDATE", [digest(code)], one=True)
        if not row or row["expires_at"] <= int(time.time()):
            fail(422, "El código es inválido o venció. Solicita otro a administración.")
        query("UPDATE usuarios SET password_hash=? WHERE id=?", [hash_password(payload["password"]), row["user_id"]], write=True)
        query("DELETE FROM sesiones WHERE user_id=?", [row["user_id"]], write=True)
        query("DELETE FROM recuperaciones_acceso WHERE user_id=?", [row["user_id"]], write=True)
        notify(row["user_id"], None, "Se recuperó el acceso y se cerraron las sesiones anteriores.")
    return {"ok": True}


@improvements.post("/admin/reports/<report_id>/accept")
@case_worker
def accept_case(report_id):
    with transaction():
        query("SELECT id FROM reportes WHERE id=? FOR UPDATE", [report_id], one=True)
        report = report_access(report_id, admin=True)
        if g.user["role"] not in ("especialista", "moderador") or report["specialist_id"] != g.user["id"]:
            fail(403, "Solo el responsable asignado puede aceptar el caso.")
        if report["status"] == "Cerrado":
            fail(409, "El caso está cerrado.")
        if report["assignment_status"] != "Aceptado":
            query("UPDATE reportes SET assignment_status='Aceptado',accepted_at=NOW() WHERE id=?", [report_id], write=True)
            notify_managers(report_id, "El responsable aceptó la asignación del caso.")
            audit("Caso aceptado por responsable", report_id)
    return {"ok": True}


@improvements.get("/work-summary")
@case_worker
def work_summary():
    scope = " WHERE specialist_id=?" if g.user["role"] == "especialista" else " WHERE 1=1"
    args = [g.user["id"]] if g.user["role"] == "especialista" else []
    return {
        "pending": query("SELECT COUNT(*) n FROM reportes" + scope + " AND specialist_id IS NOT NULL AND assignment_status='Pendiente' AND status<>'Cerrado'", args, one=True)["n"],
        "overdue": query("SELECT COUNT(*) n FROM reportes" + scope + " AND due_date<CURDATE() AND status<>'Cerrado'", args, one=True)["n"],
        "tasks_overdue": query("SELECT COUNT(*) n FROM tareas t JOIN reportes r ON r.id=t.report_id WHERE t.done=0 AND t.due_date<CURDATE() AND r.status<>'Cerrado'" + (" AND r.specialist_id=?" if args else ""), args, one=True)["n"],
        "unread": query("SELECT COUNT(*) n FROM notificaciones WHERE user_id=? AND is_read=0", [g.user["id"]], one=True)["n"],
    }


@improvements.post("/admin/reports/<report_id>/referrals/<int:referral_id>/response")
@case_worker
def referral_response(report_id, referral_id):
    payload = data()
    response = text(payload.get("response"), 2000)
    status = payload.get("status")
    if len(response) < 5 or status not in ("En atención", "Concluida"):
        fail(422, "Describe la respuesta y selecciona En atención o Concluida.")
    with transaction():
        query("SELECT id FROM reportes WHERE id=? FOR UPDATE", [report_id], one=True)
        report_access(report_id, admin=True)
        referral = query("SELECT * FROM canalizaciones WHERE id=? AND report_id=? FOR UPDATE", [referral_id, report_id], one=True)
        if not referral:
            fail(404, "Canalización no encontrada.")
        user = query("SELECT specialist_type,institution_id FROM usuarios WHERE id=?", [g.user["id"]], one=True)
        if g.user["role"] != "especialista" or user["specialist_type"] != "institucion" or user["institution_id"] != referral["institution_id"]:
            fail(403, "La respuesta corresponde al especialista asignado de esta institución.")
        if referral["status"] == "Cancelada":
            fail(409, "La canalización está cancelada.")
        query("UPDATE canalizaciones SET response=?,status=?,responded_by=?,responded_at=NOW() WHERE id=?", [response, status, g.user["id"], referral_id], write=True)
        # Conserva cada respuesta anterior como observación interna del expediente.
        query("INSERT INTO notas_caso(report_id,actor_id,detail) VALUES(?,?,?)", [report_id, g.user["id"], f"Respuesta a canalización {referral_id} ({status}): {response}"[:2000]], write=True)
        notify_managers(report_id, "La institución registró una respuesta a la canalización.")
        audit("Respuesta institucional registrada", report_id)
    return {"ok": True}
