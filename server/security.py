"""Seguridad, validación y composición de expedientes compartidas por las rutas."""

import json
import hashlib
import hmac
import re
import time
from datetime import date
from functools import wraps
from flask import abort, g, request, session
from .database import query


def fail(code, message):
    """Genera un error HTTP que la aplicación convierte a JSON."""
    abort(code, description=message)


def data():
    """Acepta un objeto JSON de tamaño acotado."""
    # content_length está en bytes; se limita el JSON antes de procesarlo para evitar cuerpos excesivos.
    if request.content_length and request.content_length > 100_000:
        fail(413, "Solicitud demasiado grande.")
    # silent=True devuelve None ante JSON inválido. Debajo exigimos un dict, equivalente a un objeto JSON.
    value = request.get_json(silent=True)
    if not isinstance(value, dict):
        fail(400, "Envía un objeto JSON válido.")
    return value


def text(value, limit=500):
    """Normaliza cadenas sin convertir listas u objetos en datos válidos."""
    if not isinstance(value, str):
        return ""
    # strip quita espacios de los extremos; [:limit] limita la longitud.
    return value.strip()[:limit]


def valid_date(value):
    """Acepta únicamente fechas de calendario con formato AAAA-MM-DD."""
    try:
        # and evita intentar convertir un objeto que no sea texto; la comparación final exige el formato exacto AAAA-MM-DD.
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except (ValueError, TypeError):
        return False


def valid_email(value):
    """Comprueba la estructura básica del correo antes de guardarlo."""
    # Expresión regular: exige texto sin espacios, una @ y un punto en el dominio. Es una validación de formato, no de existencia del correo.
    return bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value))


def digest(value):
    """Calcula SHA-256 para guardar claves de seguimiento y sesión sin su valor original."""
    # encode convierte texto a bytes; hexdigest devuelve el hash en hexadecimal para guardarlo en MySQL.
    return hashlib.sha256(value.encode()).hexdigest()


def current_user():
    """Revalida el usuario y la sesión revocable en MySQL, incluso con una cookie antigua."""
    sid = session.get("sid")
    if not sid:
        return None
    row = query(
        # JOIN une sesiones y usuarios por el ID; s y u son alias cortos de esas tablas.
        "SELECT s.expires_at,u.id,u.name,u.email,u.role,u.active,u.specialist_type,u.institution_id FROM sesiones s JOIN usuarios u ON u.id=s.user_id WHERE s.token_hash=?",
        [digest(sid)],
        one=True,
    )
    # or se detiene en la primera condición verdadera; así no accedemos a campos cuando no existe la fila.
    if not row or not row["active"] or row["expires_at"] < int(time.time()):
        # pop elimina el identificador de la cookie; None evita un error si ya se había borrado.
        session.pop("sid", None)
        return None
    query(
        "UPDATE sesiones SET expires_at=? WHERE token_hash=?",
        # time.time entrega segundos desde 1970. Sumamos 1800 para renovar 30 minutos de actividad.
        [int(time.time()) + 1800, digest(sid)],
        write=True,
    )
    # Quitamos el campo interno del vencimiento antes de devolver los datos públicos de la cuenta.
    row.pop("expires_at")
    return row


def require_user(admin=False):
    """Impide acceso ciudadano a operaciones administrativas."""
    user = current_user()
    if not user:
        fail(401, "Inicia sesión para usar esta función opcional.")
    if admin and user["role"] not in ("admin", "moderador"):
        fail(403, "Acceso exclusivo de administración.")
    return user


def protected(function):
    """Decorador que exige administración y deja el usuario disponible en g.user."""

    @wraps(function)
    def wrapper(*args, **kwargs):
        """Comprueba el rol antes de ejecutar la ruta original con sus argumentos."""
        # @wraps conserva el nombre original para que Flask distinga las rutas.
        g.user = require_user(True)
        # *args reenvía argumentos por posición y **kwargs por nombre; por ejemplo, el ID de la ruta.
        return function(*args, **kwargs)

    return wrapper


def case_worker(function):
    """Permite trabajar al equipo; cada ruta limita los expedientes asignados."""
    @wraps(function)
    def wrapper(*args, **kwargs):
        g.user = require_user()
        if g.user["role"] not in ("admin", "moderador", "especialista"):
            fail(403, "Acceso exclusivo del equipo de atención.")
        return function(*args, **kwargs)
    return wrapper


def report_access(report_id, token="", admin=False):
    """Autoriza un expediente por rol, titularidad o clave privada."""
    # Expresión condicional: una ruta administrativa exige rol admin; el seguimiento público admite no tener sesión.
    user = require_user() if admin else current_user()
    report = query("SELECT * FROM reportes WHERE id=?", [report_id], one=True)
    # Solo concede acceso por cuenta si existe el reporte y la cuenta es administradora o su titular.
    allowed = (
        report
        and user
        and (user["role"] in ("admin", "moderador")
             or (user["role"] == "especialista" and report.get("specialist_id") == user["id"])
             or (not admin and report["created_by"] == user["id"]))
    )
    if not allowed and token and not admin:
        key = query(
            "SELECT token_hash FROM claves_reporte WHERE report_id=?",
            [report_id],
            one=True,
        )
        # Si no hay titular autenticado, compara la clave privada con su hash; nunca compara con una contraseña de usuario.
        allowed = key and hmac.compare_digest(key["token_hash"], digest(token))
    if not report or not allowed:
        fail(404, "No se encontró el reporte o la clave no coincide.")
    return report


def audit(action, target):
    """Guarda quién realizó una acción administrativa y sobre qué registro."""
    # getattr obtiene el usuario ya validado en esta solicitud; si falta, lo busca mediante la sesión.
    user = getattr(g, "user", None) or current_user()
    query(
        "INSERT INTO auditoria(actor_id,action,target) VALUES(?,?,?)",
        [user["id"] if user else None, action, str(target)],
        write=True,
    )


def event(report_id, title, detail="", actor=None):
    """Registra historial y notificación; los eventos ciudadanos no guardan identidad."""
    row = query(
        # MAX busca la última posición del historial; COALESCE usa 0 si no hay eventos; +1 asigna el siguiente número.
        "SELECT COALESCE(MAX(position_no),0)+1 n FROM eventos_reporte WHERE report_id=?",
        [report_id],
        one=True,
    )
    query(
        # NOW() lo calcula MySQL; guarda la hora del evento sin recibirla del navegador.
        "INSERT INTO eventos_reporte(report_id,position_no,title,detail,event_time,actor_id) VALUES(?,?,?,?,NOW(),?)",
        [report_id, row["n"], title, detail, actor],
        write=True,
    )
    report = query("SELECT created_by FROM reportes WHERE id=?", [report_id], one=True)
    if report["created_by"]:
        query(
            "INSERT INTO notificaciones(user_id,report_id,message) VALUES(?,?,?)",
            [report["created_by"], report_id, title],
            write=True,
        )


def report_detail(report, admin=False):
    """Las notas internas solo se incluyen en la respuesta administrativa."""
    rid = report["id"]
    report["timeline"] = query(
        "SELECT title,detail,event_time FROM eventos_reporte WHERE report_id=? ORDER BY position_no",
        [rid],
    )
    report["files"] = query(
        "SELECT id,original_name,mime,size_bytes FROM archivos_privados WHERE report_id=?",
        [rid],
    )
    assessment = query("SELECT * FROM evaluaciones_caso WHERE report_id=?", [rid], one=True)
    if assessment:
        assessment["answers"] = json.loads(assessment["answers"])
        assessment["indicators"] = json.loads(assessment["indicators"])
    report["assessment"] = assessment
    closures = query("SELECT result,lessons,created_at FROM cierres_caso WHERE report_id=? ORDER BY created_at,id", [rid])
    if not admin:
        for closure in closures:
            closure.pop("lessons", None)
    report["closures"] = closures
    if admin:
        report["notes"] = query(
            "SELECT n.*,u.name FROM notas_caso n JOIN usuarios u ON u.id=n.actor_id WHERE report_id=? ORDER BY n.id DESC",
            [rid],
        )
        report["referrals"] = query(
            "SELECT c.*,i.name FROM canalizaciones c JOIN instituciones i ON i.id=c.institution_id WHERE report_id=? ORDER BY c.id DESC",
            [rid],
        )
    else:
        for key in ("created_by", "updated_by", "owner", "specialist_id", "assignment_status", "accepted_at"):
            # Quita campos internos antes de enviar el expediente al seguimiento público; no los borra de MySQL.
            report.pop(key, None)
    return report
