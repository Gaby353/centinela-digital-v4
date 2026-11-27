import { esc, errors, state } from "../core.js";

export function passwordForm(recovery = false) {
  return `<form class="card section" id="${recovery ? "recover-password-form" : "password-form"}">
    <h2>${recovery ? "Usar código de recuperación" : "Cambiar mi contraseña"}</h2>
    <p>${recovery ? "Administración debe verificar tu identidad y entregarte un código de un solo uso, válido durante 30 minutos." : "Al guardar se cerrarán tus sesiones y podrás entrar con la nueva contraseña."}</p>
    <label>${recovery ? "Código de recuperación" : "Contraseña actual"}<input name="${recovery ? "code" : "current_password"}" type="password" autocomplete="${recovery ? "one-time-code" : "current-password"}" required maxlength="200"></label>
    <label>Nueva contraseña<input name="password" type="password" autocomplete="new-password" required minlength="12" maxlength="128"></label>
    <label>Repetir nueva contraseña<input name="confirmation" type="password" autocomplete="new-password" required minlength="12" maxlength="128"></label>
    ${errors()}<button class="btn">Guardar nueva contraseña</button></form>`;
}

export function recoveryAdmin(users) {
  return `<form id="recovery-issue-form" class="card section"><h2>Recuperar acceso de una cuenta</h2>
    <p>Verifica la identidad de la persona antes de generar el código. Entrégalo por un medio seguro; esta aplicación no envía correos.</p>
    <label>Cuenta<select name="user_id" required><option value="">Selecciona una cuenta</option>${users.filter(u => u.active == 1).map(u => `<option value="${u.id}">${esc(u.name)} · ${esc(u.email)}</option>`).join("")}</select></label>
    <label>Tu contraseña de administrador<input name="current_password" type="password" required autocomplete="current-password" maxlength="200"></label>
    ${errors()}<button class="btn secondary">Generar código temporal</button><div id="recovery-result" role="status"></div></form>`;
}

export function directoryEditor(item) {
  return `<details class="card section"><summary>Editar ${esc(item.name)}</summary><form data-directory-edit="${item.id}">
    <div class="field-grid">${[["name", "Nombre", 160], ["phone", "Teléfono (opcional si hay dirección)", 40], ["region", "Municipio", 100], ["address", "Dirección (necesaria para el mapa)", 500], ["service", "Servicio", 500], ["source_url", "Fuente oficial HTTPS", 600]].map(([key, label, max]) => `<label>${label}<input name="${key}" value="${esc(item[key] || "")}" maxlength="${max}" ${["phone", "address"].includes(key) ? "" : "required"} ${key === "source_url" ? 'type="url"' : ""}></label>`).join("")}</div>
    ${errors()}<button class="btn secondary">Guardar institución y mapa</button></form></details>`;
}

export function referralResponses(report) {
  return `<section class="section"><h2>Respuestas de las instituciones</h2>${report.referrals.map(ref => `<article class="card section"><h3>${esc(ref.name)}</h3><p>Estado: ${esc(ref.status)}</p>${ref.response ? `<p>${esc(ref.response)}</p><small>Registrada en la plataforma: ${esc(ref.responded_at)}</small>` : '<p class="muted">Sin respuesta institucional registrada.</p>'}
    ${state.user.role === "especialista" && state.user.specialist_type === "institucion" && state.user.institution_id === ref.institution_id && ref.status !== "Cancelada" ? `<form data-referral-response="${ref.id}"><label>Respuesta o resultado<textarea name="response" required minlength="5" maxlength="2000"></textarea></label><label>Estado<select name="status"><option>En atención</option><option>Concluida</option></select></label>${errors()}<button class="btn">Registrar respuesta institucional</button></form>` : ""}</article>`).join("") || '<p class="muted">Este caso aún no tiene canalizaciones.</p>'}</section>`;
}

export function workSummary(summary) {
  return `<div id="work-summary" class="metrics" aria-live="polite">${[["Sin aceptar", summary.pending], ["Seguimientos vencidos", summary.overdue], ["Tareas vencidas", summary.tasks_overdue], ["Avisos sin leer", summary.unread]].map(([label, count]) => `<div class="card metric"><small>${label}</small><b>${count}</b></div>`).join("")}</div>`;
}
