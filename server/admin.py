"""Operaciones administrativas; todas exigen rol admin en el servidor."""

from urllib.parse import urlparse
import re
from flask import Blueprint, request, g
from server.database import INTEGRITY_ERRORS
from .passwords import hash_password
from .database import query, transaction
from .improvements import notify, notify_managers
from .security import (
    protected,
    case_worker,
    valid_email,
    data,
    text,
    fail,
    valid_date,
    report_access,
    report_detail,
    event,
    audit,
)

# Cada ruta usa @protected: ocultar un botón en HTML no basta para proteger datos.
admin = Blueprint("admin", __name__)


@admin.get("/admin/specialists")
@protected
def specialists():
    return {"items": query("SELECT u.id,u.name,u.role,u.specialty,u.specialist_type,u.institution_id,i.name institution_name,(SELECT COUNT(*) FROM reportes r WHERE r.specialist_id=u.id AND r.status<>'Cerrado') open_cases FROM usuarios u LEFT JOIN instituciones i ON i.id=u.institution_id WHERE u.role IN ('moderador','especialista') AND u.active=1 AND (u.role='moderador' OR u.specialist_type='profesional' OR i.active=1) ORDER BY u.name")}


@admin.post("/admin/users")
@protected
def user_create():
    if g.user["role"] != "admin":
        fail(403, "Solo administración puede crear cuentas del equipo.")
    payload = data()
    name = text(payload.get("name"), 120)
    email = text(payload.get("email"), 254).lower()
    role = payload.get("role")
    specialty = text(payload.get("specialty"), 120)
    password = payload.get("password")
    specialist_type = payload.get("specialist_type", "profesional")
    institution_id = payload.get("institution_id")
    if (len(name) < 2 or not valid_email(email) or role not in ("moderador", "especialista")
            or not isinstance(password, str) or not 12 <= len(password) <= 128
            or (role == "especialista" and not specialty)):
        fail(422, "Indica nombre, correo, rol, especialidad y contraseña de 12 a 128 caracteres.")
    if role == "especialista":
        if specialist_type not in ("profesional", "institucion"):
            fail(422, "Selecciona especialista profesional o de institución.")
        if specialist_type == "institucion":
            if type(institution_id) is not int or not query("SELECT id FROM instituciones WHERE id=? AND active=1", [institution_id], one=True):
                fail(422, "Selecciona una institución activa para este especialista.")
        else:
            institution_id = None
    else:
        specialist_type, institution_id = "profesional", None
    try:
        with transaction():
            uid = query("INSERT INTO usuarios(name,email,password_hash,role,specialty,specialist_type,institution_id) VALUES(?,?,?,?,?,?,?)",
                        [name, email, hash_password(password), role, specialty if role == "especialista" else None, specialist_type, institution_id], write=True)
            audit("Cuenta de equipo creada", uid)
    except INTEGRITY_ERRORS:
        fail(409, "Ya existe una cuenta con ese correo.")
    return {"id": uid}, 201


@admin.patch("/admin/reports/<report_id>/assignment")
@protected
def assignment(report_id):
    report_access(report_id, admin=True)
    payload = data()
    sid = payload.get("specialist_id")
    if sid is not None and (type(sid) is not int or sid <= 0):
        fail(422, "Selecciona un responsable válido.")
    with transaction():
        previous = query("SELECT id,specialist_id FROM reportes WHERE id=? FOR UPDATE", [report_id], one=True)
        specialist = None
        if sid is not None:
            specialist = query("SELECT u.id,u.name FROM usuarios u LEFT JOIN instituciones i ON i.id=u.institution_id WHERE u.id=? AND u.role IN ('moderador','especialista') AND u.active=1 AND (u.role='moderador' OR u.specialist_type='profesional' OR i.active=1) FOR UPDATE", [sid], one=True)
            if not specialist:
                fail(422, "Selecciona un moderador o especialista activo.")
        if previous["specialist_id"] == sid:
            return {"ok": True}
        query("UPDATE reportes SET specialist_id=?,owner=?,updated_by=?,assignment_status='Pendiente',accepted_at=NULL WHERE id=?",
              [sid, specialist["name"] if specialist else "Sin asignar", g.user["id"], report_id], write=True)
        notify(sid, report_id, "Tienes un nuevo caso asignado. Abre el expediente para aceptar la atención.")
        notify(previous["specialist_id"], None, "Se retiró una asignación de tu bandeja de casos.")
        audit("Asignación responsable " + str(sid), report_id)
    return {"ok": True}


@admin.get("/admin/reports")
@admin.get("/cases")
@case_worker
def reports():
    """19 GET /admin/reports y 36 GET /cases: lista y filtra hasta 500 expedientes."""
    # Guardará condiciones SQL permitidas; args guardará por separado los valores que envía el formulario.
    where = []
    args = []
    if g.user["role"] == "especialista":
        where.append("specialist_id=?")
        args.append(g.user["id"])
    for key in ("status", "type", "risk", "date"):
        if request.args.get(key):
            # La lista fija de campos evita usar nombres arbitrarios de columnas; date corresponde a report_date en MySQL.
            where.append(("report_date" if key == "date" else key) + "=?")
            args.append(text(request.args[key]))
    if request.args.get("q"):
        where.append("(id LIKE ? OR zone LIKE ?)")
        # Los signos % son comodines de LIKE: permiten buscar el texto dentro de un folio o municipio.
        term = "%" + text(request.args["q"], 100) + "%"
        # Añade el mismo valor dos veces, una por cada ? de la condición id LIKE ? OR zone LIKE ?.
        args.extend([term, term])
    sql = "SELECT id,type,zone,report_date,status,risk,owner,created_at,assignment_status,accepted_at,due_date,specialist_id FROM reportes"
    if where:
        # join une condiciones con AND para que todos los filtros seleccionados se cumplan.
        sql += " WHERE " + " AND ".join(where)
    return {
        "items": query(sql + " ORDER BY created_at DESC LIMIT 500", args),
        "limit": 500,
    }


@admin.get("/admin/stats")
@protected
def statistics():
    """20 GET /admin/stats: conteos reales, satisfacción y tareas vencidas."""
    return {
        # COUNT cuenta reportes; GROUP BY devuelve un conteo por estado en lugar de una fila por reporte.
        "closures": query("SELECT COUNT(*) total FROM cierres_caso", one=True)["total"],
        "risks": query("SELECT risk,COUNT(*) total FROM reportes GROUP BY risk"),
        "lessons": query("SELECT report_id,lessons,created_at FROM cierres_caso WHERE lessons<>'' ORDER BY created_at DESC LIMIT 50"),
        "statuses": query("SELECT status,COUNT(*) total FROM reportes GROUP BY status"),
        "types": query("SELECT type,COUNT(*) total FROM reportes GROUP BY type"),
        "urgent": query(
            "SELECT COUNT(*) n FROM reportes WHERE risk='Urgente' AND status<>'Cerrado'",
            one=True,
        )["n"],
        # AVG calcula el promedio de puntuaciones; si no hay encuestas puede devolver NULL.
        "satisfaction": query(
            "SELECT COUNT(*) total,AVG(score) average FROM encuestas", one=True
        ),
        "overdue": query(
            "SELECT COUNT(*) n FROM tareas WHERE done=0 AND due_date<CURDATE()",
            one=True,
        )["n"],
    }


@admin.get("/admin/reports/<report_id>")
@case_worker
def detail(report_id):
    """21 GET /admin/reports/{id}: expediente con notas y archivos privados."""
    return {"report": report_detail(report_access(report_id, admin=True), True)}


@admin.patch("/admin/reports/<report_id>")
@case_worker
def update_report(report_id):
    """22 PATCH /admin/reports/{id}: registra estado, prioridad, responsable y acción pública."""
    report_access(report_id, admin=True)
    payload = data()
    status = text(payload.get("status"))
    risk = text(payload.get("risk"))
    action = text(payload.get("action"), 500)
    lessons = text(payload.get("lessons"), 2000)
    if payload.get("due") and not valid_date(payload["due"]):
        fail(422, "Indica una fecha de seguimiento válida.")
    if (
        status not in ["Nuevo", "En proceso", "Canalizado", "Cerrado"]
        or risk not in ["Baja", "Media", "Alta", "Urgente"]
        or len(action) < 5
    ):
        fail(422, "Revisa estado, prioridad y describe la acción realizada.")
    with transaction():
        query("SELECT id FROM reportes WHERE id=? FOR UPDATE", [report_id], one=True)
        report = report_access(report_id, admin=True)
        query(
            "UPDATE reportes SET status=?,risk=?,owner=?,next_action=?,due_date=?,updated_by=? WHERE id=?",
            [
                status,
                risk,
                report["owner"],
                action,
                payload.get("due") if valid_date(payload.get("due")) else None,
                g.user["id"],
                report_id,
            ],
            write=True,
        )
        if status == "Cerrado" and report["status"] != "Cerrado":
            from .workflow import record_closure
            record_closure(report_id, action, lessons, g.user["id"])
        event(report_id, status, action, g.user["id"])
        audit("Actualización de caso", report_id)
    return {"ok": True}


def action_data(report_id):
    """Valida un expediente y la descripción de una acción administrativa."""
    report_access(report_id, admin=True)
    payload = data()
    description = text(payload.get("detail"), 2000)
    if len(description) < 5:
        fail(422, "Describe la acción con al menos cinco caracteres.")
    return payload, description


@admin.post("/admin/reports/<report_id>/notes")
@case_worker
def note(report_id):
    """23 POST /admin/reports/{id}/notes: nota interna que no se muestra al reportante."""
    # Desempaquetado: recibe en dos variables el formulario validado y la descripción de la acción.
    payload, description = action_data(report_id)
    with transaction():
        query("SELECT id FROM reportes WHERE id=? FOR UPDATE", [report_id], one=True)
        report_access(report_id, admin=True)
        query(
            "INSERT INTO notas_caso(report_id,actor_id,detail) VALUES(?,?,?)",
            [report_id, g.user["id"], description],
            write=True,
        )
        report = query("SELECT specialist_id FROM reportes WHERE id=?", [report_id], one=True)
        if report["specialist_id"] != g.user["id"]:
            notify(report["specialist_id"], report_id, "Hay una nueva nota interna en tu caso asignado.")
        audit("notes", report_id)
    return {"ok": True}, 201


@admin.post("/admin/reports/<report_id>/referrals")
@protected
def referral(report_id):
    """24 POST /admin/reports/{id}/referrals: registra orientación, sin envío externo automático."""
    payload, description = action_data(report_id)
    institution = query(
        "SELECT * FROM instituciones WHERE id=? AND active=1",
        [payload.get("institution_id", 0)],
        one=True,
    )
    if not institution:
        fail(422, "Selecciona una institución activa.")
    with transaction():
        query("SELECT id FROM reportes WHERE id=? FOR UPDATE", [report_id], one=True)
        query(
            "INSERT INTO canalizaciones(report_id,institution_id,actor_id,detail) VALUES(?,?,?,?)",
            [report_id, institution["id"], g.user["id"], description[:500]],
            write=True,
        )
        query(
            "UPDATE reportes SET status='Canalizado',route=? WHERE id=?",
            [institution["name"], report_id],
            write=True,
        )
        event(
            report_id,
            "Canalizado",
            "Orientación hacia "
            + institution["name"]
            + ". La recepción externa debe confirmarse por separado.",
            g.user["id"],
        )
        audit("referrals", report_id)
        report = query("SELECT specialist_id FROM reportes WHERE id=?", [report_id], one=True)
        notify(report["specialist_id"], report_id, "Se registró una canalización en tu caso asignado.")
    return {"ok": True}, 201


@admin.patch("/admin/reports/<report_id>/referrals/<int:referral_id>")
@protected
def referral_update(report_id, referral_id):
    """Gestiona el seguimiento interno sin borrar el historial de canalización."""
    report_access(report_id, admin=True)
    status = data().get("status")
    if status not in ("Pendiente", "En atención", "Concluida", "Cancelada"):
        fail(422, "Selecciona un estado de canalización válido.")
    with transaction():
        query("SELECT id FROM reportes WHERE id=? FOR UPDATE", [report_id], one=True)
        row = query("SELECT id FROM canalizaciones WHERE id=? AND report_id=? FOR UPDATE", [referral_id, report_id], one=True)
        if not row:
            fail(404, "Canalización no encontrada en este expediente.")
        query("UPDATE canalizaciones SET status=? WHERE id=?", [status, referral_id], write=True)
        # Mantiene la institución vigente al cancelar o reabrir una canalización.
        latest = query("SELECT i.name FROM canalizaciones c JOIN instituciones i ON i.id=c.institution_id WHERE c.report_id=? AND c.status<>'Cancelada' ORDER BY c.id DESC LIMIT 1", [report_id], one=True)
        query("UPDATE reportes SET route=?,updated_by=? WHERE id=?", [latest["name"] if latest else None, g.user["id"], report_id], write=True)
        audit("Canalización " + str(referral_id) + ": " + status, report_id)
    return {"ok": True}


@admin.post("/admin/reports/<report_id>/tasks")
@case_worker
def task_create(report_id):
    """25 POST /admin/reports/{id}/tasks: crea una tarea con fecha límite."""
    payload, description = action_data(report_id)
    if not valid_date(payload.get("due_date")):
        fail(422, "Indica una fecha válida.")
    with transaction():
        query("SELECT id FROM reportes WHERE id=? FOR UPDATE", [report_id], one=True)
        report_access(report_id, admin=True)
        query(
            "INSERT INTO tareas(report_id,title,due_date,actor_id) VALUES(?,?,?,?)",
            [report_id, description[:300], payload["due_date"], g.user["id"]],
            write=True,
        )
        audit("tasks", report_id)
    return {"ok": True}, 201


@admin.get("/admin/tasks")
@case_worker
def tasks():
    """26 GET /admin/tasks: tareas ordenadas por estado y vencimiento."""
    if g.user["role"] == "especialista":
        return {"items": query("SELECT t.* FROM tareas t JOIN reportes r ON r.id=t.report_id WHERE r.specialist_id=? ORDER BY t.done,t.due_date LIMIT 500", [g.user["id"]])}
    return {"items": query("SELECT * FROM tareas ORDER BY done,due_date LIMIT 500")}


@admin.patch("/admin/tasks/<int:item_id>")
@case_worker
def task_update(item_id):
    """27 PATCH /admin/tasks/{id}: completa o reabre una tarea."""
    payload = data()
    if not isinstance(payload.get("done"), bool):
        fail(422, "Estado inválido.")
    with transaction():
        task = query("SELECT report_id FROM tareas WHERE id=?", [item_id], one=True)
        if not task:
            fail(404, "Tarea no encontrada.")
        query("SELECT id FROM reportes WHERE id=? FOR UPDATE", [task["report_id"]], one=True)
        report_access(task["report_id"], admin=True)
        query("UPDATE tareas SET done=? WHERE id=?", [int(payload["done"]), item_id], write=True)
        audit("Tarea actualizada", item_id)
    return {"ok": True}


@admin.get("/admin/users")
@admin.get("/users")
@protected
def users():
    """28 GET /admin/users y 37 GET /users: cuentas sin hashes de contraseña."""
    if g.user["role"] != "admin":
        fail(403, "Solo administración puede gestionar cuentas.")
    return {
        "items": query(
            "SELECT u.id,u.name,u.email,u.role,u.specialty,u.specialist_type,u.institution_id,i.name institution_name,u.active,u.last_login FROM usuarios u LEFT JOIN instituciones i ON i.id=u.institution_id ORDER BY u.id DESC"
        )
    }


@admin.patch("/admin/users/<int:item_id>")
@protected
def user_update(item_id):
    """29 PATCH /admin/users/{id}: activa o desactiva otra cuenta."""
    payload = data()
    if g.user["role"] != "admin":
        fail(403, "Solo administración puede gestionar cuentas.")
    if item_id == g.user["id"]:
        fail(409, "No puedes modificar tu propio acceso.")
    if not isinstance(payload.get("active"), bool):
        fail(422, "Estado inválido.")
    query(
        "UPDATE usuarios SET active=? WHERE id=?",
        [int(payload["active"]), item_id],
        write=True,
    )
    # Desactivar la cuenta también borra sus sesiones; una cookie antigua ya no permitirá seguir usando la API.
    if not payload["active"]:
        query("DELETE FROM sesiones WHERE user_id=?", [item_id], write=True)
    audit("Estado de cuenta", item_id)
    return {"ok": True}


@admin.get("/admin/audit")
@protected
def audit_list():
    """30 GET /admin/audit: últimas 200 acciones de administración."""
    return {
        "items": query(
            # LEFT JOIN conserva la acción auditada aunque ya no exista su usuario; a.* significa todos los campos de auditoria.
            "SELECT a.*,u.name FROM auditoria a LEFT JOIN usuarios u ON u.id=a.actor_id ORDER BY a.id DESC LIMIT 200"
        )
    }


@admin.get("/admin/requests")
@protected
def requests_list():
    """31 GET /admin/requests: últimas 200 solicitudes de atención."""
    return {"items": query("SELECT * FROM solicitudes ORDER BY id DESC LIMIT 200")}


@admin.patch("/admin/requests/<int:item_id>")
@protected
def request_update(item_id):
    """32 PATCH /admin/requests/{id}: actualiza el estado de una solicitud."""
    payload = data()
    if payload.get("status") not in ["Pendiente", "En atención", "Resuelta"]:
        fail(422, "Estado inválido.")
    query(
        "UPDATE solicitudes SET status=? WHERE id=?",
        [payload["status"], item_id],
        write=True,
    )
    audit("Solicitud actualizada", item_id)
    return {"ok": True}


@admin.get("/admin/feedback")
@protected
def feedback_list():
    """33 GET /admin/feedback: últimas 200 valoraciones recibidas."""
    return {
        "items": query("SELECT * FROM encuestas ORDER BY created_at DESC LIMIT 200")
    }


@admin.post("/admin/directory")
@protected
def directory_create():
    """34 POST /admin/directory: añade una institución con teléfono y fuente HTTPS."""
    payload = data()
    # Comprensión de diccionario: recorre cada nombre y su límite, limpia el valor y lo guarda con la misma clave.
    fields = {
        key: text(payload.get(key), limit)
        for key, limit in [
            ("name", 160),
            ("phone", 40),
            ("region", 100),
            ("service", 500),
            ("source_url", 600),
            ("address", 500),
        ]
    }
    # all exige que todos los campos tengan contenido; values obtiene los valores sin sus nombres.
    if not all(fields[key] for key in ("name", "region", "service", "source_url")) or not (fields["phone"] or fields["address"]):
        fail(422, "Completa todos los campos.")
    # urlparse separa protocolo y dominio para validar la fuente antes de guardarla.
    url = urlparse(fields["source_url"])
    if (
        # El patrón solo admite +, dígitos, espacios, paréntesis y guiones, entre 3 y 40 caracteres.
        (fields["phone"] and not re.fullmatch(r"[+0-9 ()-]{3,40}", fields["phone"]))
        or url.scheme != "https"
        or not url.hostname
    ):
        fail(422, "Revisa el teléfono y una fuente HTTPS válida.")
    item_id = query(
        "INSERT INTO instituciones(name,phone,region,service,source_url,address,verified_at) VALUES(?,?,?,?,?,?,CURDATE())",
        # El orden coincide con las columnas del INSERT porque fields conserva el orden en que se construyó.
        list(fields.values()),
        write=True,
    )
    audit("Institución añadida", item_id)
    return {"ok": True}, 201
