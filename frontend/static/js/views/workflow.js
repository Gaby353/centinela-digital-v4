import { esc, state, types, errors } from "../core.js";

export const questions = {
  injuries: "¿Hay lesiones o necesidad de atención médica?",
  threats: "¿Hay amenazas de daño grave o uso de armas?",
  repeated: "¿La violencia se repite o está aumentando?",
  vulnerable: "¿Hay menores o personas dependientes en riesgo?",
  unsafe: "¿Falta un lugar seguro o una red de apoyo?",
};

export function assessmentForm(d) {
  return `<fieldset><legend>Evaluación inicial (opcional)</legend><p>Marca las situaciones presentes. Sirve para priorizar la revisión; el equipo confirmará la evaluación.</p>${Object.entries(questions).map(([key, label]) => `<label class="check"><input type="checkbox" name="assessment_${key}" ${d.assessment?.[key] ? "checked" : ""}>${label}</label>`).join("")}</fieldset>`;
}

export function locationFields(d) {
  return `<fieldset><legend>Coordenadas del incidente (opcionales)</legend><p>Indica el lugar del incidente. Usa tu ubicación actual solo si el incidente ocurrió donde estás.</p><div class="field-grid"><label>Latitud<input name="latitude" type="number" min="-90" max="90" step="any" value="${esc(d.latitude ?? "")}"></label><label>Longitud<input name="longitude" type="number" min="-180" max="180" step="any" value="${esc(d.longitude ?? "")}"></label></div><button type="button" class="btn secondary small" data-action="incident-location">Usar mi ubicación actual</button> <button type="button" class="text-button" data-action="clear-location">Quitar coordenadas</button><p id="location-status" role="status"></p></fieldset>`;
}

export function caseAssessment(r) {
  const a = r.assessment;
  return `<section class="card section"><h2>Evaluación inicial y cierre</h2>${a ? `<p><b>Prioridad inicial:</b> ${esc(a.risk)} · <b>Actual:</b> ${esc(r.risk)}</p><ul>${a.indicators.map(i => `<li>${esc(i)}</li>`).join("") || "<li>Sin indicadores adicionales declarados.</li>"}</ul>${a.latitude != null ? `<p>Coordenadas del incidente: ${esc(a.latitude)}, ${esc(a.longitude)}</p>` : ""}<p class="muted">Clasificación orientativa, sujeta a revisión del equipo.</p>` : "<p>Este expediente es anterior al cuestionario inicial.</p>"}${r.closures.map(c => `<article class="notice"><h3>Cierre · ${esc(c.created_at)}</h3><p>${esc(c.result)}</p><b>Lecciones aprendidas (internas)</b><p>${esc(c.lessons || "Sin lecciones registradas")}</p></article>`).join("")}</section>`;
}

export function routingRules(items) {
  return `<h1>Canalización automática</h1><p>Las reglas se aplican a nuevos reportes. Gana la primera coincidencia por prioridad (1 primero); los empates usan el identificador de regla. Sin coincidencia, el equipo revisa manualmente. Los avisos llegan a las cuentas de la plataforma.</p><form id="routing-rule-form" class="card"><h2>Nueva regla</h2><label>Nombre<input name="name" minlength="3" maxlength="160" required></label><label>Tipo<select name="case_type"><option value="">Cualquier tipo</option>${types.map(t => `<option>${esc(t)}</option>`).join("")}</select></label><label>Prioridad del caso<select name="risk"><option value="">Cualquier prioridad</option>${["Baja", "Media", "Alta", "Urgente"].map(r => `<option>${r}</option>`).join("")}</select></label><label>Municipio (vacío: cualquiera)<input name="zone" maxlength="120"></label><label>Institución<select name="institution_id" required><option value="">Selecciona</option>${state.directory.map(i => `<option value="${i.id}">${esc(i.name)}</option>`).join("")}</select></label><label>Orden de aplicación<input name="priority" type="number" min="1" max="1000" value="100" required></label><p>Si la institución tiene especialistas activos, se asigna el primero disponible por identificador y recibe una notificación; en caso contrario, administración recibe un aviso para completar la asignación.</p>${errors()}<button class="btn">Crear regla</button></form><section class="section"><h2>Reglas registradas</h2>${items.map(r => `<article class="card section"><h3>${esc(r.name)}</h3><p>${esc(r.case_type || "Todos los tipos")} · ${esc(r.risk || "Todas las prioridades")} · ${esc(r.zone || "Todos los municipios")}</p><p>${esc(r.institution_name)} · Orden ${r.priority} · ${r.active ? "Activa" : "Inactiva"}</p><button class="btn secondary" data-routing-rule="${esc(r.id)}" data-active="${r.active ? "0" : "1"}">${r.active ? "Desactivar" : "Activar"}</button></article>`).join("") || "<p>Aún no hay reglas. Se conserva la canalización manual.</p>"}</section>`;
}

export function improvementSummary(stats) {
  return `<section class="card section"><h2>Cierre y mejora continua</h2><p>${stats.closures} cierre(s) documentado(s).</p><div class="actions">${stats.risks.map(r => `<span>${esc(r.risk)}: <b>${r.total}</b></span>`).join("")}</div><h3>Lecciones aprendidas recientes</h3>${stats.lessons.map(l => `<article class="notice"><a href="#admin-caso/${esc(l.report_id)}">${esc(l.report_id)}</a><p>${esc(l.lessons)}</p><small>${esc(l.created_at)}</small></article>`).join("") || "<p>Las lecciones se registran al cerrar un caso.</p>"}</section>`;
}
