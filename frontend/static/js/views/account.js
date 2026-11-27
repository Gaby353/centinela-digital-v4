import { passwordForm } from "./work-tools.js";
// Funciones opcionales que requieren cuenta ciudadana.
import {
  state,
  api,
  head,
  button,
  empty,
  esc,
  errors,
  status,
} from "../core.js";
// async permite esperar consultas con await. Sin cuenta se devuelve una invitación; reportar sigue disponible.
async function account(page) {
  if (!state.user)
    return /* HTML */ `<div class="container">
      ${head("Tu cuenta es opcional", "Solo los borradores, el historial personal y las notificaciones requieren iniciar sesión.")}
      <div class="card">
        ${button("Iniciar sesión", "login")}
        ${button("Reportar sin cuenta", "reporte", "secondary")}
      </div>
    </div>`;
  // Los paréntesis esperan la respuesta antes de leer items; Flask filtra la lista por la cuenta autenticada.
  const items = (await api("/my-reports")).items;
  let content = "";
  if (page === "notificaciones") {
    const n = (await api("/notifications")).items;
    // El ternario distingue lista vacía; map crea una tarjeta por aviso y join une su HTML. data-read identifica qué aviso marcar.
    content = `<h2>Notificaciones</h2>${n.length ? n.map((x) => `<article class="card"><h3>${esc(x.message)}</h3><p>${esc(x.report_id || "Cuenta")} · ${esc(x.created_at)}</p>${x.report_id && ["admin", "moderador", "especialista"].includes(state.user.role) ? `<a class="source" href="#admin-caso/${encodeURIComponent(x.report_id)}">Abrir expediente →</a>` : ""}${x.is_read == 1 ? "<small>Leída</small>" : `<button class="btn secondary small" data-read="${x.id}">Marcar como leída</button>`}</article>`).join("") : empty("Aún no hay notificaciones.")}`;
  } else if (page === "perfil") {
    // esc protege nombre y correo al colocarlos en atributos HTML; readonly evita editar el correo en esta pantalla.
    content = `<form id="profile-form" class="card"><h2>Mi perfil</h2><label>Nombre<input name="name" value="${esc(state.user.name)}" minlength="2" maxlength="120" required></label><label>Correo<input value="${esc(state.user.email)}" readonly></label>${errors()}<button class="btn">Guardar cambios</button></form>${passwordForm()}`;
  } else {
    // items.map genera una fila por reporte y data-track-id conecta su botón con showTracked en app.js; no expone reportes ajenos.
    content = `<div class="band"><div><h2>¿Qué necesitas hacer hoy?</h2><p>Tus reportes identificados y herramientas de seguimiento.</p></div>${button("Nuevo reporte", "reporte")}</div><div class="actions"><button class="btn secondary" data-action="load-draft">Continuar borrador</button>${button("Notificaciones", "notificaciones", "secondary")}${button("Mi perfil", "perfil", "secondary")}</div><div class="card"><h2>Mis reportes</h2><p class="muted">Los reportes anónimos se consultan con folio y clave.</p>${items.length ? `<div class="table-wrap"><table><thead><tr><th>Folio</th><th>Fecha</th><th>Tipo</th><th>Estado</th><th>Acción</th></tr></thead><tbody>${items.map((r) => `<tr><td>${esc(r.id)}</td><td>${esc(r.report_date)}</td><td>${esc(r.type)}</td><td>${status(r.status)}</td><td><button class="text-button" data-track-id="${esc(r.id)}">Ver detalle →</button></td></tr>`).join("")}</tbody></table></div>` : empty("Todavía no tienes reportes identificados.")}</div>`;
  }
  return /* HTML */ `<div class="container">
    ${head(`Hola, ${esc(state.user.name)}`, "Este espacio solo muestra información de tu cuenta.")}
    <div class="tabs">
      ${button("Mi espacio", ["admin", "moderador", "especialista"].includes(state.user.role) ? "admin" : "cuenta", "secondary small")}${button("Notificaciones", "notificaciones", "secondary small")}${button("Perfil", "perfil", "secondary small")}
    </div>
    ${content}
  </div>`;
}

export { account };
