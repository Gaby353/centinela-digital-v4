import { caseAssessment, routingRules, improvementSummary } from "./workflow.js";
// Vistas administrativas; los permisos reales se comprueban además en Flask.
import {
  API,
  state,
  api,
  head,
  button,
  empty,
  esc,
  errors,
  status,
  types,
  phoneCard,
} from "../core.js";
import { recoveryAdmin, directoryEditor, referralResponses, workSummary } from "./work-tools.js";
import { localDate } from "./public.js";
function specialistLabel(user) {
  if (user.role === "moderador") return "Moderador";
  return user.specialist_type === "institucion"
    ? `Especialista de institución · ${user.institution_name || "Institución no disponible"}`
    : "Especialista profesional";
}
function staffFields() {
  return `<label>Tipo de especialista<select name="specialist_type" id="staff-type"><option value="profesional">Especialista profesional</option><option value="institucion">Especialista de institución</option></select></label>
    <label id="staff-institution-field" hidden>Institución del especialista<select name="institution_id" id="staff-institution" disabled><option value="">Selecciona una institución</option>${state.directory.map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}</select></label>`;
}
const adminLinks = [
  ["admin", "Resumen"],
  ["admin-reportes", "Gestión de reportes"],
  ["admin-tareas", "Tareas y seguimiento"],
  ["notificaciones", "Notificaciones"],
  ["perfil", "Mi perfil y contraseña"],
  ["admin-directorio", "Directorio"],
  ["admin-reglas", "Canalización automática"],
  ["admin-usuarios", "Usuarios"],
  ["admin-solicitudes", "Solicitudes"],
  ["admin-encuestas", "Retroalimentación"],
  ["admin-auditoria", "Auditoría"],
];
// Desestructuración [href, label]: extrae los dos valores de cada enlace. El ternario marca la sección activa del menú.
function adminShell(page, html) {
  return /* HTML */ `<div class="admin-layout">
    <aside class="admin-sidebar">
      <div class="eyebrow">ESPACIO DE TRABAJO</div>
      ${adminLinks.filter(([href]) => state.user.role === "especialista" ? ["admin-reportes", "admin-tareas", "notificaciones", "perfil"].includes(href) : state.user.role === "moderador" ? href !== "admin-usuarios" : true).map(([href, label]) => `<a href="#${href}" class="${page === href ? "active" : ""}">${label}</a>`).join("")}
    </aside>
    <div class="admin-content">${html}</div>
  </div>`;
}
// El ternario elige tabla o aviso vacío; map crea filas, esc protege textos y join concatena sin comas.
function reportsTable(rows) {
  return rows.length
    ? `<div class="table-wrap"><table><thead><tr><th>Folio / Fecha</th><th>Tipo / Municipio</th><th>Prioridad</th><th>Estado</th><th>Responsable</th><th>Acción</th></tr></thead><tbody>${rows.map((r) => `<tr><td><b>${esc(r.id)}</b><br><small>${esc(r.report_date)}</small></td><td>${esc(r.type)}<br><small>${esc(r.zone)}</small></td><td>${status(r.risk)}</td><td>${status(r.status)}</td><td>${esc(r.owner)}${r.specialist_id ? `<br><small>${esc(r.assignment_status)}</small>` : ""}${r.due_date && r.due_date < localDate() && r.status !== "Cerrado" ? `<br><strong class="overdue-label">Seguimiento vencido: ${esc(r.due_date)}</strong>` : ""}</td><td><div class="actions"><a class="btn small" href="#admin-caso/${esc(r.id)}/atender">Atender caso</a>${["admin", "moderador"].includes(state.user?.role) ? `<a class="btn secondary small" href="#admin-caso/${esc(r.id)}/asignar">${r.specialist_id ? "Reasignar caso" : "Asignar caso"}</a>` : ""}<a href="#admin-caso/${esc(r.id)}">Ver expediente</a></div></td></tr>`).join("")}</tbody></table></div>`
    : empty("No hay reportes que coincidan con los filtros.");
}
async function admin(page) {
  // ?. permite leer role sin error si user es null. Esto decide la pantalla; Flask vuelve a comprobar el permiso real.
  if (!["admin", "moderador", "especialista"].includes(state.user?.role))
    return /* HTML */ `<div class="container">
      ${head("Acceso administrativo", "El servidor protege esta información con permisos de administrador.")}
      <div class="card">
        ${button("Entrar como administrador", "admin-login")}
      </div>
    </div>`;
  const specialist = state.user.role === "especialista";
  let html = "";
  if (page.startsWith("admin-caso/")) {
    // Separa admin-caso/FOLIO por / y toma el folio que está en la segunda posición.
    const id = page.split("/")[1];
    // encodeURIComponent codifica caracteres especiales del folio para usarlo como parte de una URL.
    const r = (await api("/admin/reports/" + encodeURIComponent(id))).report;
    state.specialists = specialist ? [] : (await api("/admin/specialists")).items;
    state.adminReport = r;
    html = adminCase(r) + referralResponses(r);
  } else if (specialist && (page === "admin" || page === "admin-reportes")) {
    const rows = (await api("/admin/reports")).items;
    state.reportRows = rows;
    html = head("Mis casos asignados", "Consulta tus expedientes, registra observaciones y organiza el seguimiento.") + `<div class="card"><h2>${rows.length} caso(s) asignado(s)</h2>${reportsTable(rows)}</div>`;
  } else if (specialist && page !== "admin-tareas") {
    html = head("Acceso restringido", "Utiliza Mis casos asignados o Tareas y seguimiento.");
  } else if (page === "admin" || page === "admin-reportes") {
    // Desestructuración: asigna por orden dos respuestas independientes que se solicitan en paralelo.
    const [stats, rows] = await Promise.all([
      api("/admin/stats"),
      api("/admin/reports"),
    ]);
    // reduce acumula los conteos empezando en 0; Number evita sumar como texto si MySQL devolvió una cadena.
    const total = stats.statuses.reduce((a, x) => a + Number(x.total), 0);
    // Construye indicadores y filtros: find localiza los casos nuevos, ?. admite que no exista ese estado y || muestra cero.
    // Los map crean opciones; toFixed(1) muestra el promedio con un decimal. No calcula estadísticas nuevas en el navegador.
    html = `${head(page === "admin" ? "Panel de administración" : "Gestión de reportes", "Revisa los casos, prioriza la atención y registra cada acción.", "CENTINELA DIGITAL / ADMINISTRACIÓN")}<div class="metrics">${[
      ["Reportes recibidos", total],
      ["Nuevos", stats.statuses.find((x) => x.status === "Nuevo")?.total || 0],
      ["Prioridad urgente", stats.urgent],
      ["Tareas vencidas", stats.overdue],
    ]
      .map(
        ([label, n]) =>
          `<div class="card metric"><small>${label}</small><b>${n}</b></div>`,
      )
      .join(
        "",
      )}</div><div class="card"><div class="section-head"><div><h2>Registro de reportes</h2><p>Hasta 500 resultados por consulta. Usa los filtros para acotar.</p></div><button class="btn secondary small" data-action="export-csv">Exportar CSV</button></div><form id="filter-form" class="filters"><input name="q" aria-label="Buscar folio o municipio" placeholder="Buscar folio o municipio"><select name="status" aria-label="Estado"><option value="">Todos los estados</option>${["Nuevo", "En proceso", "Canalizado", "Cerrado"].map((s) => `<option>${s}</option>`).join("")}</select><select name="risk" aria-label="Prioridad"><option value="">Todas las prioridades</option>${["Urgente", "Alta", "Media", "Baja"].map((s) => `<option>${s}</option>`).join("")}</select><select name="type" aria-label="Tipo"><option value="">Todos los tipos</option>${types.map((s) => `<option>${s}</option>`).join("")}</select><input name="date" type="date" aria-label="Fecha del reporte"><button class="btn small">Filtrar</button></form><div id="reports-table">${reportsTable(rows.items)}</div></div>${page === "admin" ? `<div class="section two-col"><div class="card"><h2>Situaciones reportadas</h2>${stats.types.length ? stats.types.map((t) => `<p>${esc(t.type)} <b>${t.total}</b><progress value="${t.total}" max="${total}" style="width:100%" aria-label="${esc(t.type)}"></progress></p>`).join("") : empty("Las estadísticas aparecerán al recibir reportes.")}</div><div class="card"><h3>Experiencia de atención</h3><p>${stats.satisfaction.average ? Number(stats.satisfaction.average).toFixed(1) + " / 5" : "Sin valoraciones"}</p><small>${stats.satisfaction.total} encuesta(s) recibida(s).</small><div class="actions"><button class="btn secondary small" data-action="print">Imprimir resumen</button></div></div></div>` : ""}`;
    if (page === "admin") html += improvementSummary(stats);
    state.reportRows = rows.items;
  } else if (page === "admin-reglas") {
    html = routingRules((await api("/admin/routing-rules")).items);
  } else if (page === "admin-tareas") {
    const rows = (await api("/admin/tasks")).items;
    html =
      head(
        "Tareas y seguimiento",
        "Las fechas vencidas se destacan para priorizar el trabajo.",
      ) +
      `<div class="card">${rows.length ? `<div class="table-wrap"><table><thead><tr><th>Reporte</th><th>Tarea</th><th>Fecha límite</th><th>Estado</th><th>Acción</th></tr></thead><tbody>${rows.map((t) => `<tr><td><a href="#admin-caso/${esc(t.report_id)}">${esc(t.report_id)}</a></td><td>${esc(t.title)}</td><td>${esc(t.due_date)}</td><td>${status(t.done == 1 ? "Cerrado" : t.due_date < localDate() ? "Urgente" : "Pendiente")}</td><td><button class="text-button" data-task="${t.id}" data-done="${t.done == 1 ? 0 : 1}">${t.done == 1 ? "Reabrir" : "Completar"}</button></td></tr>`).join("")}</tbody></table></div>` : empty("No hay tareas. Añade una desde el expediente de un reporte.")}</div>`;
  } else if (page === "admin-usuarios") {
    const rows = (await api("/admin/users")).items;
    html =
      head(
        "Usuarios y acceso",
        "Las cuentas ciudadanas no pueden consultar ni modificar expedientes ajenos.",
      ) +
      `${recoveryAdmin(rows)}<form class="card section" id="staff-form"><h2>Crear cuenta del equipo</h2><div class="field-grid"><label>Nombre<input name="name" required minlength="2" maxlength="120"></label><label>Correo<input name="email" type="email" required maxlength="254"></label><label>Rol<select name="role"><option value="especialista">Especialista</option><option value="moderador">Moderador</option></select></label>${staffFields()}<label>Especialidad (obligatoria para especialistas)<input name="specialty" required list="specialties" maxlength="120" placeholder="Psicología, Derecho, Trabajo social..."><datalist id="specialties"><option value="Psicología"><option value="Derecho"><option value="Trabajo social"><option value="Medicina"></datalist></label><label>Contraseña inicial<input name="password" type="password" required minlength="12" maxlength="128" autocomplete="new-password"></label></div>${errors()}<button class="btn">Crear cuenta</button></form><div class="card table-wrap"><table><thead><tr><th>Nombre</th><th>Correo</th><th>Rol</th><th>Estado</th><th>Acción</th></tr></thead><tbody>${rows.map((u) => `<tr><td>${esc(u.name)}</td><td>${esc(u.email)}</td><td>${esc(u.role === "especialista" ? specialistLabel(u) : u.role)}${u.specialty ? `<br><small>${esc(u.specialty)}</small>` : ""}</td><td>${u.active == 1 ? "Activa" : "Inactiva"}</td><td>${u.id == state.user.id ? "Tu cuenta" : `<button class="text-button" data-user="${u.id}" data-active="${u.active == 1 ? 0 : 1}">${u.active == 1 ? "Desactivar" : "Activar"}</button>`}</td></tr>`).join("")}</tbody></table></div>`;
  } else if (page === "admin-directorio") {
    html =
      head(
        "Directorio de apoyo",
        "Administra recursos con teléfonos y fuentes verificables.",
      ) +
      `<form class="card" id="institution-form"><h2>Añadir institución</h2><div class="field-grid">${[
        ["name", "Nombre"],
        ["phone", "Teléfono (opcional si hay dirección)"],
        ["address", "Dirección para el mapa"],
        ["region", "Municipio o región"],
        ["source_url", "Fuente oficial (HTTPS)"],
      ]
        .map(
          ([n, l]) =>
            `<label>${l}<input name="${n}" ${["phone", "address"].includes(n) ? "" : "required"} ${n === "source_url" ? 'type="url"' : ""}></label>`,
        )
        .join(
          "",
        )}</div><label>Servicio ofrecido<input name="service" required maxlength="500"></label>${errors()}<button class="btn">Guardar institución</button></form><div class="type-grid section">${/* Crea las opciones del selector de instituciones a partir del catálogo activo. */ state.directory.map(d => phoneCard(d) + directoryEditor(d)).join("")}</div>`;
  } else if (page === "admin-solicitudes") {
    const rows = (await api("/admin/requests")).items;
    html =
      head(
        "Solicitudes de atención",
        "Soporte, recuperación de acceso y solicitudes sobre datos personales.",
      ) +
      `<div class="three-grid">${rows.map((r) => `<article class="card"><span class="eyebrow">SOL-${r.id} / ${esc(r.kind)}</span><h3>${esc(r.contact)}</h3><p style="white-space:pre-wrap">${esc(r.message)}</p><small>${esc(r.created_at)}</small><label>Estado<select data-request="${r.id}">${["Pendiente", "En atención", "Resuelta"].map((s) => `<option ${s === r.status ? "selected" : ""}>${s}</option>`).join("")}</select></label></article>`).join("") || empty("No hay solicitudes pendientes.")}</div>`;
  } else if (page === "admin-encuestas") {
    const rows = (await api("/admin/feedback")).items;
    html =
      head("Retroalimentación", "Comentarios recibidos al cerrar los casos.") +
      `<div class="three-grid">${rows.map((r) => `<article class="card"><h3>${r.score} / 5</h3><p>${esc(r.comment || "Sin comentario")}</p><a href="#admin-caso/${esc(r.report_id)}">${esc(r.report_id)}</a></article>`).join("") || empty("No hay encuestas registradas.")}</div>`;
  } else {
    const rows = (await api("/admin/audit")).items;
    html =
      head(
        "Bitácora de auditoría",
        "Últimas 200 acciones administrativas. No contiene descripciones de los casos.",
      ) +
      `<div class="card table-wrap"><table><thead><tr><th>Fecha</th><th>Responsable</th><th>Acción</th><th>Referencia</th></tr></thead><tbody>${rows.map((r) => `<tr><td>${esc(r.created_at)}</td><td>${esc(r.name || "Sistema")}</td><td>${esc(r.action)}</td><td>${esc(r.target)}</td></tr>`).join("")}</tbody></table>${!rows.length ? empty("La bitácora aún no tiene acciones.") : ""}</div>`;
  }
  if (["admin", "admin-reportes", "admin-tareas"].includes(page)) html = workSummary(await api("/work-summary")) + html;
  return adminShell(page, html);
}
// r es el expediente autorizado. Sus listas files/timeline/notes/referrals se convierten a HTML con map y join.
// Math.ceil(size_bytes/1024) redondea el tamaño a KB; selected marca opciones actuales y esc protege textos de la base.
// Las notas internas solo llegan por la API administrativa; el historial público se distingue en el propio formulario.
function adminCase(r) {
  const specialist = state.user.role === "especialista";
  const acceptance = r.specialist_id === state.user.id && ["moderador", "especialista"].includes(state.user.role) && r.status !== "Cerrado" ? `<div class="card section"><h3>Aceptación del caso</h3>${r.assignment_status === "Aceptado" ? `<p>Aceptaste este caso el ${esc(r.accepted_at)}.</p>` : '<p>Confirma que recibiste la asignación para comenzar su atención.</p><button class="btn" data-action="accept-case">Aceptar caso asignado</button>'}</div>` : "";
  const assignment = specialist ? "" : `<form class="card section" id="assignment-form"><h3>Asignar responsable del caso</h3><p>Elige un moderador, especialista profesional o especialista de institución. Los especialistas consultan únicamente sus casos asignados; administración y moderación conservan la supervisión.</p><p>Responsable actual: ${esc(r.owner)}</p><label>Responsable<select name="specialist_id"><option value="">Sin asignar</option>${state.specialists.map(s => `<option value="${s.id}" ${s.id === r.specialist_id ? "selected" : ""}>${esc(s.name)} · ${esc(specialistLabel(s))} · ${esc(s.specialty || "Atención y seguimiento")} · ${s.open_cases} caso(s) abierto(s)</option>`).join("")}</select></label>${errors()}<button class="btn">Guardar asignación</button></form>`;
  return `${head("Expediente del reporte", `${esc(r.id)} · ${esc(r.type)} · ${esc(r.zone)}`)}<div class="actions">${button("← Volver a reportes", "admin-reportes", "secondary small")}<button class="btn secondary small" data-action="print">Imprimir expediente</button></div>${caseAssessment(r)}<div class="two-col"><div><article class="card"><h2>Situación reportada</h2><p style="white-space:pre-wrap">${esc(r.description)}</p><p><b>Fecha:</b> ${esc(r.report_date)}<br><b>Referencia:</b> ${esc(r.location || "No proporcionada")}<br><b>Contacto:</b> ${r.anonymous == 1 ? "Sin datos personales" : esc(r.contact || "No proporcionado")}</p><h3>Evidencias</h3>${/* Ternario: muestra enlaces privados de evidencia o un mensaje sin archivos. */ r.files.length ? r.files.map((f) => `<p><a href="${API}/files/${f.id}">${esc(f.original_name)} ↓</a> <small>${Math.ceil(f.size_bytes / 1024)} KB</small></p>`).join("") : '<p class="muted">No se adjuntaron archivos.</p>'}<h3>Historial visible para la persona reportante</h3><ul class="timeline">${/* Crea un elemento del historial por evento y conserva el orden recibido de Flask. */ r.timeline.map((t) => `<li><h3>${esc(t.title)}</h3><p>${esc(t.detail)}</p><small>${esc(t.event_time)}</small></li>`).join("")}</ul></article><form class="card section" id="note-form"><h2>Observaciones internas</h2><label>Nota de evaluación<textarea name="detail" required minlength="5" maxlength="2000"></textarea></label><button class="btn secondary">Guardar nota interna</button>${/* Solo el administrador recibe estas notas internas; esc evita interpretarlas como etiquetas. */ r.notes.map((n) => `<div class="notice"><b>${esc(n.name)}</b><p>${esc(n.detail)}</p><small>${esc(n.created_at)}</small></div>`).join("")}</form>${!specialist ? `<form class="card section" id="referral-form"><h2>Registrar canalización</h2><p class="muted">Registra la orientación realizada. No envía el expediente a la institución.</p><label>Institución de seguridad o apoyo<select name="institution_id" required><option value="">Selecciona una institución</option>${state.directory.map((d) => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}</select></label><label>Motivo o acción de canalización<textarea name="detail" required minlength="5" maxlength="500"></textarea></label><button class="btn secondary">Registrar canalización</button>${/* Presenta las canalizaciones registradas; estos datos no prueban recepción externa automática. */ r.referrals.map((c) => `<div class="notice"><b>${esc(c.name)}</b><p>${esc(c.detail)}</p><small>${esc(c.created_at)}</small><label>Estado de canalización<select data-referral="${c.id}">${["Pendiente", "En atención", "Concluida", "Cancelada"].map(value => `<option ${value === c.status ? "selected" : ""}>${value}</option>`).join("")}</select></label></div>`).join("")}</form>` : `<section class="card section"><h3>Institución de apoyo</h3><p>${esc(r.route || "Sin institución asignada")}</p>${r.referrals.map(c => `<p><b>${esc(c.name)}</b>: ${esc(c.detail)} · ${esc(c.status)}</p>`).join("")}</section>`}</div><div>${acceptance}${assignment}<form class="card" id="case-form"><h3>Evaluación y atención</h3><label>Estado<select name="status">${["Nuevo", "En proceso", "Canalizado", "Cerrado"].map((s) => `<option ${s === r.status ? "selected" : ""}>${s}</option>`).join("")}</select></label><label>Prioridad<select name="risk">${["Baja", "Media", "Alta", "Urgente"].map((s) => `<option ${s === r.risk ? "selected" : ""}>${s}</option>`).join("")}</select></label><p><b>Responsable del caso:</b> ${esc(r.owner)}</p><label>Próxima fecha<input name="due" type="date" value="${esc(r.due_date || "")}"></label><label>Acción realizada / resultado<textarea name="action" required minlength="5" maxlength="1000"></textarea></label><small>Este texto será visible en el seguimiento. Al cerrar, se conserva como resultado del cierre. No incluyas notas internas.</small><label>Lecciones aprendidas al cerrar (internas, opcionales)<textarea name="lessons" maxlength="2000"></textarea></label>${errors()}<button class="btn">Guardar atención del caso</button></form><form class="card section" id="case-files"><h3>Agregar evidencia al expediente</h3><label>Documento, imagen, audio o video<input type="file" name="file" accept=".jpg,.jpeg,.png,.pdf,.mp3,.wav,.mp4" required></label><p>Hasta 5 evidencias por caso, 15 MB por archivo.</p>${errors()}<button class="btn secondary">Guardar evidencia</button></form><form class="card section" id="task-form"><h3>Nueva tarea</h3><label>Acción pendiente<input name="detail" required minlength="5" maxlength="300"></label><label>Fecha límite<input name="due_date" type="date" required></label><button class="btn secondary">Crear tarea</button></form></div></div>`;
}

export { admin, reportsTable };
