"""Evaluación orientativa, canalización configurable y memoria de los cierres."""
import json
import math
import secrets
from flask import Blueprint, g
from .database import query, transaction
from .security import data, text, fail, protected, audit, event
from .improvements import notify, notify_managers

workflow = Blueprint("workflow", __name__)
QUESTIONS = {
    "injuries": "Lesiones o necesidad de atención médica",
    "threats": "Amenazas de daño grave o uso de armas",
    "repeated": "Violencia repetida o en aumento",
    "vulnerable": "Menores o personas dependientes en riesgo",
    "unsafe": "Sin un lugar seguro o red de apoyo",
}
RISKS = ("Baja", "Media", "Alta", "Urgente")


def evaluate(payload):
    answers = payload.get("assessment", {})
    if not isinstance(answers, dict) or any(k not in QUESTIONS or type(v) is not bool for k, v in answers.items()):
        fail(422, "Revisa las respuestas de la evaluación inicial.")
    if "urgent" in payload and type(payload["urgent"]) is not bool:
        fail(422, "Indica si existe peligro inmediato.")
    indicators = [label for key, label in QUESTIONS.items() if answers.get(key)]
    if payload.get("urgent"):
        risk = "Urgente"
        indicators.insert(0, "Peligro inmediato declarado")
    elif answers.get("injuries") or answers.get("threats") or payload.get("type") == "Sexual":
        risk = "Alta"
        if payload.get("type") == "Sexual":
            indicators.append("Violencia sexual reportada")
    elif sum(answers.values()) >= 2:
        risk = "Alta"
    else:
        # No rebaja automáticamente el nivel de los reportes anteriores.
        risk = "Media"
    latitude, longitude = payload.get("latitude"), payload.get("longitude")
    if latitude is not None or longitude is not None:
        if (type(latitude) not in (int, float) or type(longitude) not in (int, float)
                or not math.isfinite(latitude) or not math.isfinite(longitude)
                or not -90 <= latitude <= 90 or not -180 <= longitude <= 180):
            fail(422, "Las coordenadas del incidente no son válidas.")
    return answers, indicators, risk, latitude, longitude


def save_assessment(report_id, evaluation):
    answers, indicators, risk, latitude, longitude = evaluation
    query("INSERT INTO evaluaciones_caso(report_id,answers,risk,indicators,latitude,longitude) VALUES(?,?,?,?,?,?)",
          [report_id, json.dumps(answers), risk, json.dumps(indicators, ensure_ascii=False), latitude, longitude], write=True)
    notify_managers(report_id, "Nuevo reporte. Prioridad inicial: " + risk)


def automatic_referral(report_id, kind, risk, zone):
    """Una regla explícita gana por prioridad. Sin coincidencia conserva revisión manual."""
    rule = query("SELECT r.*,i.name institution_name FROM reglas_canalizacion r JOIN instituciones i ON i.id=r.institution_id JOIN usuarios u ON u.id=r.actor_id WHERE r.active=1 AND i.active=1 AND u.active=1 AND u.role IN ('admin','moderador') AND (r.case_type='' OR r.case_type=?) AND (r.risk='' OR r.risk=?) AND (r.zone='' OR r.zone=?) ORDER BY r.priority,r.id LIMIT 1",
                 [kind, risk, zone], one=True)
    if not rule:
        return False
    query("INSERT INTO canalizaciones(report_id,institution_id,actor_id,detail) VALUES(?,?,?,?)",
          [report_id, rule["institution_id"], rule["actor_id"], "Regla automática: " + rule["name"]], write=True)
    query("UPDATE reportes SET status='Canalizado',route=? WHERE id=?", [rule["institution_name"], report_id], write=True)
    # Solo se asigna a personal de la institución de destino, con acceso real al caso.
    worker = query("SELECT u.id,u.name FROM usuarios u WHERE u.active=1 AND u.role='especialista' AND u.specialist_type='institucion' AND u.institution_id=? ORDER BY u.id LIMIT 1", [rule["institution_id"]], one=True)
    if worker:
        query("UPDATE reportes SET specialist_id=?,owner=?,assignment_status='Pendiente',accepted_at=NULL WHERE id=?", [worker["id"], worker["name"], report_id], write=True)
        notify(worker["id"], report_id, "Nueva canalización a tu institución. Revisa y acepta el caso.")
    notify_managers(report_id, "Canalización automática: " + rule["institution_name"] + (". Responsable notificado." if worker else ". Falta asignar un responsable institucional."))
    event(report_id, "Canalizado", "Orientación hacia " + rule["institution_name"] + ". La recepción de la atención debe confirmarse.")
    return True


@workflow.get("/admin/routing-rules")
@protected
def routing_rules():
    return {"items": query("SELECT r.*,i.name institution_name FROM reglas_canalizacion r JOIN instituciones i ON i.id=r.institution_id ORDER BY r.priority,r.id")}


@workflow.post("/admin/routing-rules")
@protected
def create_rule():
    from .public import TYPES
    payload = data()
    name = text(payload.get("name"), 160)
    kind, risk, zone = text(payload.get("case_type"), 80), text(payload.get("risk"), 20), text(payload.get("zone"), 120)
    priority, institution = payload.get("priority"), payload.get("institution_id")
    if (len(name) < 3 or kind not in ["", *TYPES] or risk not in ["", *RISKS]
            or type(priority) is not int or not 1 <= priority <= 1000 or type(institution) is not int):
        fail(422, "Revisa nombre, tipo, riesgo, institución y prioridad (1 a 1000).")
    with transaction():
        if not query("SELECT id FROM instituciones WHERE id=? AND active=1", [institution], one=True):
            fail(422, "Selecciona una institución activa.")
        rid = secrets.token_hex(16)
        query("INSERT INTO reglas_canalizacion(id,name,case_type,risk,zone,institution_id,priority,actor_id) VALUES(?,?,?,?,?,?,?,?)",
              [rid, name, kind, risk, zone, institution, priority, g.user["id"]], write=True)
        audit("Regla de canalización creada", rid)
    return {"id": rid}, 201


@workflow.patch("/admin/routing-rules/<rule_id>")
@protected
def toggle_rule(rule_id):
    active = data().get("active")
    if type(active) is not bool:
        fail(422, "Estado de regla inválido.")
    with transaction():
        if not query("SELECT id FROM reglas_canalizacion WHERE id=? FOR UPDATE", [rule_id], one=True):
            fail(404, "Regla no encontrada.")
        query("UPDATE reglas_canalizacion SET active=? WHERE id=?", [int(active), rule_id], write=True)
        audit("Regla activada" if active else "Regla desactivada", rule_id)
    return {"ok": True}


def record_closure(report_id, result, lessons="", actor=None):
    query("INSERT INTO cierres_caso(id,report_id,result,lessons,actor_id) VALUES(?,?,?,?,?)",
          [secrets.token_hex(16), report_id, result, lessons, actor], write=True)
