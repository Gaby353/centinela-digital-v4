"""Endpoints públicos y de cuenta. La numeración conserva el catálogo original."""

import json
import secrets
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import filetype
from io import BytesIO
from server.database import INTEGRITY_ERRORS, postgres_enabled
from flask import Blueprint, request, session, current_app, send_file
from .passwords import hash_password, verify_password
from .database import query, transaction
from .security import (
    data,
    text,
    valid_date,
    valid_email,
    fail,
    digest,
    current_user,
    require_user,
    report_access,
    report_detail,
    event,
    audit,
)

# Blueprint reúne estas rutas; no crea otro servidor.
public = Blueprint("public", __name__)
TYPES = [
    "Física",
    "Psicológica",
    "Sexual",
    "Económica",
    "Patrimonial",
    "Digital",
    "Acoso",
    "Amenazas",
    "Otra / No lo sé",
]


@public.get("/auth")
def auth_status():
    """01 GET /auth: consulta sesión y entrega token CSRF, sin exigir cuenta."""
    # Crea CSRF para cualquier visita, incluso sin cuenta; setdefault conserva la clave si ya existe.
    session.setdefault("csrf", secrets.token_hex(24))
    return {"user": current_user(), "csrf": session["csrf"]}


@public.post("/auth")
def login_register():
    """02 POST /auth: registro ciudadano o inicio de sesión, con límite de intentos."""
    payload = data()
    # get devuelve None si falta el campo; text lo normaliza y lower evita diferencias entre mayúsculas y minúsculas.
    email = text(payload.get("email"), 254).lower()
    password = payload.get("password")
    if not valid_email(email) or not isinstance(password, str) or len(password) > 200:
        fail(400, "Revisa el correo y la contraseña.")
    # Agrupamos los intentos por correo durante 15 minutos (900 segundos).
    bucket = digest("login:" + email)
    # Usamos segundos enteros para comparar la ventana de intentos y el vencimiento de las sesiones.
    now = int(time.time())
    row = query("SELECT * FROM limites_acceso WHERE bucket=?", [bucket], one=True)
    if row and now - row["window_start"] < 900 and row["attempts"] >= 8:
        fail(429, "Demasiados intentos. Espera 15 minutos.")
    # ON DUPLICATE KEY UPDATE actualiza el contador si el correo ya tiene registro.
    query(
        "INSERT INTO limites_acceso VALUES(?,1,?) ON DUPLICATE KEY UPDATE attempts=IF(window_start < ?,1,attempts+1),window_start=IF(window_start < ?,VALUES(window_start),window_start)",
        # Cada elemento corresponde a un ? del SQL: identifica el correo, la hora actual y el inicio de la ventana de 15 minutos.
        [bucket, now, now - 900, now - 900],
        write=True,
    )
    if payload.get("operation", "login") == "register":
        name = text(payload.get("name"), 120)
        if len(name) < 2 or len(password) < 12:
            fail(400, "Escribe tu nombre y una contraseña de al menos 12 caracteres.")
        try:
            query(
                "INSERT INTO usuarios(name,email,password_hash,role,active) VALUES(?,?,?,'ciudadano',1)",
                [name, email, hash_password(password)],
                write=True,
            )
        # La restricción UNIQUE del correo impide cuentas duplicadas incluso ante registros simultáneos.
        except INTEGRITY_ERRORS:
            fail(409, "Ese correo ya está registrado.")
        return {"ok": True}, 201
    if payload.get("operation", "login") != "login":
        fail(400, "Operación no disponible.")
    user = query("SELECT * FROM usuarios WHERE email=?", [email], one=True)
    if (
        not user
        or not user["active"]
        or not verify_password(user["password_hash"], password)
    ):
        fail(401, "Correo o contraseña incorrectos, o cuenta inactiva.")
    if payload.get("admin") and user["role"] not in ("admin", "moderador", "especialista"):
        fail(403, "Esta cuenta no tiene acceso administrativo.")
    if session.get("sid"):
        query(
            "DELETE FROM sesiones WHERE token_hash=?",
            [digest(session["sid"])],
            write=True,
        )
    # La cookie guarda un identificador aleatorio, nunca la contraseña.
    # MySQL guarda su hash y permite revocar la sesión antes de que expire.
    sid = secrets.token_hex(32)
    session["sid"] = sid
    query(
        "INSERT INTO sesiones(token_hash,user_id,expires_at) VALUES(?,?,?)",
        [digest(sid), user["id"], now + 1800],
        write=True,
    )
    query("UPDATE usuarios SET last_login=NOW() WHERE id=?", [user["id"]], write=True)
    query("DELETE FROM limites_acceso WHERE bucket=?", [bucket], write=True)
    return {"user": current_user()}


@public.delete("/auth")
def logout():
    """03 DELETE /auth: revoca la sesión en servidor y borra su cookie."""
    if session.get("sid"):
        query(
            "DELETE FROM sesiones WHERE token_hash=?",
            [digest(session["sid"])],
            write=True,
        )
    session.clear()
    return {"ok": True}


@public.get("/directory")
def directory():
    """04 GET /directory: directorio público de instituciones activas."""
    return {"items": query("SELECT * FROM instituciones WHERE active=1 ORDER BY id")}


@public.get("/content")
def content():
    """05 GET /content: contenidos preventivos y fuentes oficiales."""
    return {"items": query("SELECT * FROM contenidos WHERE active=1 ORDER BY id")}


@public.post("/reports")
def create_report():
    """06 POST /reports: guarda un reporte sin exigir cuenta y genera folio y clave."""
    payload = data()
    kind = text(payload.get("type"), 80)
    description = text(payload.get("description"), 12000)
    day = text(payload.get("date"), 10)
    zone = text(payload.get("zone"), 120)
    # La zona horaria de México decide qué fecha cuenta como hoy, aunque el equipo use otra zona.
    today = datetime.now(ZoneInfo("America/Mexico_City")).date().isoformat()
    if (
        kind not in TYPES
        or len(description) < 20
        or not valid_date(day)
        or day > today
        or not zone
        or payload.get("consent") is not True
    ):
        fail(
            422,
            "Selecciona tipo, municipio y fecha; describe al menos 20 caracteres y acepta el aviso.",
        )
    if time.time() - session.get("last_report", 0) < 10:
        fail(429, "Espera unos segundos antes de enviar otro reporte.")
    # Combina prefijo, año y bytes aleatorios en hexadecimal para generar el folio sin usar el nombre de la persona.
    report_id = "CD-" + today[:4] + "-" + secrets.token_hex(6).upper()
    token = secrets.token_hex(16)
    user = current_user()
    # Solo el booleano false solicita identificación; si el campo falta, el reporte se considera anónimo.
    anon = payload.get("anonymous", True) is not False
    from .workflow import evaluate, save_assessment, automatic_referral
    evaluation = evaluate(payload)
    # Reporte, clave, consentimiento e historial se guardan juntos.
    # Si falla una inserción, transaction deshace todas las de este bloque.
    with transaction():
        query(
            "INSERT INTO reportes(id,type,title,zone,location,report_date,risk,anonymous,contact,description,created_by) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            [
                report_id,
                kind,
                "Reporte de " + kind,
                zone,
                text(payload.get("location"), 300),
                day,
                evaluation[2],
                # Convierte True/False en 1/0 para la columna numérica de MySQL.
                int(anon),
                # None se guarda como NULL: un reporte anónimo no almacena el contacto enviado.
                None if anon else text(payload.get("contact"), 300),
                description,
                # Solo vincula una cuenta si inició sesión y eligió identificarse; evita asociar reportes anónimos.
                user["id"] if user and not anon else None,
            ],
            write=True,
        )
        query(
            "INSERT INTO claves_reporte VALUES(?,?)",
            [report_id, digest(token)],
            write=True,
        )
        query(
            "INSERT INTO consentimientos(report_id,version) VALUES(?,?)",
            [report_id, "2026-11-01"],
            write=True,
        )
        event(
            report_id, "Reporte recibido", "Pendiente de revisión por administración."
        )
        save_assessment(report_id, evaluation)
        routed = automatic_referral(report_id, kind, evaluation[2], zone)
    session["last_report"] = time.time()
    return {"id": report_id, "token": token, "status": "Canalizado" if routed else "Nuevo", "risk": evaluation[2]}, 201


@public.post("/track")
def track():
    """07 POST /track: expediente público mediante folio y clave o sesión del titular."""
    payload = data()
    return {
        "report": report_detail(
            report_access(text(payload.get("id"), 32), text(payload.get("token"), 64))
        )
    }


@public.post("/reports/<report_id>/files")
def upload(report_id):
    """08 POST /reports/{id}/files: hasta cinco evidencias, 15 MB cada una; valida firma binaria."""
    report_access(report_id, text(request.form.get("token"), 64))
    file = request.files.get("file")
    if not file or not file.filename:
        fail(422, "Selecciona un archivo.")
    # Lee hasta 15 MiB más un byte: ese byte extra permite detectar exceso sin cargar un archivo enorme completo.
    payload = file.read(15 * 1024 * 1024 + 1)
    if len(payload) > 15 * 1024 * 1024:
        fail(413, "El archivo supera 15 MB.")
    # No basta con renombrar un archivo a .jpg: comprobamos su firma binaria.
    mime = filetype.guess_mime(payload)
    if mime not in [
        "image/jpeg",
        "image/png",
        "application/pdf",
        "audio/mpeg",
        "audio/wav",
        "audio/x-wav",
        "video/mp4",
    ]:
        fail(415, "Usa JPG, PNG, PDF, MP3, WAV o MP4.")
    # El nombre aleatorio en disco evita usar rutas o nombres suministrados por quien sube la evidencia.
    name = secrets.token_hex(24)
    # El operador / de Path une la carpeta privada y el nombre; no significa división numérica.
    path = Path(current_app.config["UPLOAD_DIR"]) / name
    try:
        with transaction():
            # FOR UPDATE bloquea esta fila hasta terminar la transacción.
            # Evita superar cinco archivos con dos envíos simultáneos.
            query(
                "SELECT id FROM reportes WHERE id=? FOR UPDATE", [report_id], one=True
            )
            count = query(
                "SELECT COUNT(*) n FROM archivos_privados WHERE report_id=?",
                [report_id],
                one=True,
            )["n"]
            if count >= 5:
                fail(422, "Máximo cinco evidencias por reporte.")
            if not postgres_enabled():
                path.write_bytes(payload)
            # Normaliza separadores y toma solo el último componente del nombre; se usa al descargar, no como ruta de almacenamiento.
            original = text(file.filename.replace("\\", "/").split("/")[-1], 255)
            if postgres_enabled():
                query(
                    "INSERT INTO archivos_privados(report_id,original_name,storage_name,mime,size_bytes,payload) VALUES(?,?,?,?,?,?)",
                    [report_id, original, name, mime, len(payload), payload],
                    write=True,
                )
            else:
                query(
                    "INSERT INTO archivos_privados(report_id,original_name,storage_name,mime,size_bytes) VALUES(?,?,?,?,?)",
                    [report_id, original, name, mime, len(payload)],
                    write=True,
                )
    except Exception:
        # Si falla el registro en MySQL, elimina el archivo recién creado; missing_ok evita fallar si no llegó a escribirse.
        path.unlink(missing_ok=True)
        raise
    return {"ok": True}, 201


@public.post("/reports/<report_id>/cancel")
def cancel(report_id):
    """09 POST /reports/{id}/cancel: retira un reporte antes de canalizarlo."""
    payload = data()
    report_access(report_id, text(payload.get("token"), 64))
    with transaction():
        report = query(
            "SELECT * FROM reportes WHERE id=? FOR UPDATE", [report_id], one=True
        )
        if report["status"] not in ["Nuevo", "En proceso"]:
            fail(409, "Solo puedes retirar un reporte antes de canalizarlo o cerrarlo.")
        query(
            "UPDATE reportes SET status='Cerrado',next_action='Retirado por la persona reportante' WHERE id=?",
            [report_id],
            write=True,
        )
        from .workflow import record_closure
        record_closure(report_id, "Retirado por la persona reportante")
        event(report_id, "Reporte retirado", "Cierre solicitado antes de canalización.")
    return {"ok": True}


@public.post("/reports/<report_id>/feedback")
def feedback(report_id):
    """10 POST /reports/{id}/feedback: registra valoración de 1 a 5 al cerrar el caso."""
    payload = data()
    report = report_access(report_id, text(payload.get("token"), 64))
    if report["status"] != "Cerrado":
        fail(409, "La encuesta estará disponible al cerrar el caso.")
    try:
        score = int(payload.get("score", 0))
    except (TypeError, ValueError):
        score = 0
    # range no incluye el extremo final: aquí acepta 1, 2, 3, 4 y 5.
    if score not in range(1, 6):
        fail(422, "Selecciona una valoración de 1 a 5.")
    query(
        "INSERT INTO encuestas(report_id,score,comment) VALUES(?,?,?) ON DUPLICATE KEY UPDATE score=VALUES(score),comment=VALUES(comment)",
        [report_id, score, text(payload.get("comment"), 1000)],
        write=True,
    )
    return {"ok": True}


@public.post("/requests")
def requests_create():
    """11 POST /requests: soporte, datos personales o recuperación manual de acceso."""
    payload = data()
    kind = text(payload.get("kind"), 30)
    email = text(payload.get("contact"), 254)
    message = text(payload.get("message"), 4000)
    if (
        kind not in ["Soporte", "Datos personales", "Recuperar acceso"]
        or not valid_email(email)
        or len(message) < 10
    ):
        fail(
            422, "Revisa el correo y describe tu solicitud con al menos 10 caracteres."
        )
    user = current_user()
    report_id = query(
        "INSERT INTO solicitudes(user_id,kind,contact,message) VALUES(?,?,?,?)",
        [user["id"] if user else None, kind, email, message],
        write=True,
    )
    return {"id": report_id}, 201


@public.get("/my-reports")
def my_reports():
    """12 GET /my-reports: solo reportes identificados del usuario autenticado."""
    user = require_user()
    return {
        "items": query(
            "SELECT id,type,report_date,status,risk FROM reportes WHERE created_by=? ORDER BY created_at DESC",
            [user["id"]],
        )
    }


@public.get("/draft")
def get_draft():
    """13 GET /draft: recupera el borrador personal."""
    row = query(
        "SELECT payload FROM borradores WHERE user_id=?",
        [require_user()["id"]],
        one=True,
    )
    # loads convierte el texto JSON guardado en un diccionario; si no hay borrador, devuelve null al navegador.
    return {"draft": json.loads(row["payload"]) if row else None}


@public.put("/draft")
def save_draft():
    """14 PUT /draft: guarda el borrador de la cuenta, sin archivos."""
    user_id = require_user()["id"]
    payload = data()
    query(
        "INSERT INTO borradores(user_id,payload) VALUES(?,?) ON DUPLICATE KEY UPDATE payload=VALUES(payload),updated_at=NOW()",
        # dumps convierte el formulario a texto JSON para MySQL; ensure_ascii=False conserva los acentos legibles.
        [user_id, json.dumps(payload, ensure_ascii=False)],
        write=True,
    )
    return {"ok": True}


@public.delete("/draft")
def delete_draft():
    """15 DELETE /draft: elimina únicamente el borrador propio."""
    query("DELETE FROM borradores WHERE user_id=?", [require_user()["id"]], write=True)
    return {"ok": True}


@public.get("/notifications")
def notifications():
    """16 GET /notifications: últimas 100 notificaciones de la cuenta."""
    return {
        "items": query(
            "SELECT * FROM notificaciones WHERE user_id=? ORDER BY id DESC LIMIT 100",
            [require_user()["id"]],
        )
    }


@public.patch("/notifications/<int:item_id>")
def read_notification(item_id):
    """17 PATCH /notifications/{id}: marca una notificación propia como leída."""
    query(
        # Las dos condiciones evitan modificar una notificación ajena aunque se conozca su ID.
        "UPDATE notificaciones SET is_read=1 WHERE id=? AND user_id=?",
        [item_id, require_user()["id"]],
        write=True,
    )
    return {"ok": True}


@public.patch("/profile")
def profile():
    """18 PATCH /profile: actualiza el nombre de la propia cuenta."""
    user = require_user()
    name = text(data().get("name"), 120)
    if len(name) < 2:
        fail(422, "Escribe al menos dos caracteres.")
    query("UPDATE usuarios SET name=? WHERE id=?", [name, user["id"]], write=True)
    return {"user": current_user()}


@public.get("/files/<int:item_id>")
def download(item_id):
    """35 GET /files/{id}: descarga privada de evidencia, solo administrador."""
    user = require_user()
    if user["role"] not in ("admin", "moderador", "especialista"):
        fail(403, "Acceso exclusivo del equipo de atención.")
    file = query("SELECT * FROM archivos_privados WHERE id=?", [item_id], one=True)
    if not file:
        fail(404, "Archivo no encontrado.")
    report_access(file["report_id"], admin=True)
    path = Path(current_app.config["UPLOAD_DIR"]) / file["storage_name"]
    content = BytesIO(file["payload"]) if file.get("payload") is not None else path
    if isinstance(content, Path) and not content.is_file():
        fail(404, "Archivo no disponible.")
    audit("Descarga de evidencia", item_id)
    return send_file(
        content,
        # Solicita descargar la evidencia como adjunto, en lugar de abrir su contenido dentro de la página.
        as_attachment=True,
        download_name=file["original_name"],
        # Se entrega como archivo binario para descarga; el nombre original se conserva con download_name.
        mimetype="application/octet-stream",
    )
