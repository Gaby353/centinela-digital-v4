import { assessmentForm, locationFields, questions } from "./workflow.js";
import { passwordForm } from "./work-tools.js";
// Pantallas públicas: inicio, reporte, seguimiento, ayuda y acceso opcional.
import { securityMap } from "./security-map.js";
import {
  $,
  api,
  esc,
  icon,
  types,
  state,
  button,
  head,
  empty,
  status,
  errors,
  phoneCard,
  safeURL,
  carousel,
} from "../core.js";
// Las plantillas insertan tarjetas con map y join. Cada fila del menú rápido tiene icono, título, texto, botón y destino.
function home() {
  return /* HTML */ `<section class="hero">
      <div class="hero-inner">
        <div>
          <span class="badge">Un espacio para escucharte</span>
          <h1>Tu voz merece<br /><span>ser escuchada.</span></h1>
          <p>
            Reporta una situación de violencia, encuentra orientación y conoce
            tus opciones de apoyo. No tienes que hacerlo a solas.
          </p>
          <div class="actions">
            ${button("Reportar una situación →", "reporte")}${button("Consultar seguimiento", "seguimiento", "secondary")}
          </div>
          <div class="privacy-line">
            ♧ No necesitas una cuenta para reportar.
          </div>
        </div>
        <div class="hero-art">
          <img
            src="static/images/centinela-digital.jpg"
            alt="Escudo y logotipo de Centinela Digital"
          /><span class="badge">Tu tranquilidad es importante</span>
        </div>
      </div>
    </section>
    <div class="container">
      <div class="quick-grid">
        ${[
          [
            "report",
            "Reportar una situación",
            "Cuéntanos qué pasó. Puedes hacerlo sin proporcionar tu identidad.",
            "Iniciar reporte",
            "reporte",
          ],
          [
            "search",
            "Consultar seguimiento",
            "Usa tu folio y clave privada para conocer el estado de tu reporte.",
            "Consultar mi folio",
            "seguimiento",
          ],
          [
            "heart",
            "Encontrar apoyo",
            "Consulta teléfonos y recursos del Estado de México y Chimalhuacán.",
            "Explorar directorio",
            "directorio",
          ],
        ]
          .map(
            (x) =>
              `<article class="card quick-card">${icon(x[0])}<div><h3>${x[1]}</h3><p>${x[2]}</p><a href="#${x[4]}">${x[3]} →</a></div></article>`,
          )
          .join("")}
      </div>
      ${carousel("phones", "Hay apoyo cerca de ti", "Teléfonos de orientación y emergencia. Sin registro, sin barreras.", state.directory.map(phoneCard).join("") || empty("El directorio no está disponible. En una emergencia llama al 911."))}${carousel("violence", "Reconocer también es cuidar", "La violencia puede tomar distintas formas. Todas merecen atención.", state.content.map((c, i) => `<article class="card type-card"><span class="number">0${i + 1} / IDENTIFICA</span><h3>Violencia ${esc(c.title.toLowerCase())}</h3><p>${esc(c.description)}</p><a href="#prevencion" class="source">Conocer más →</a></article>`).join(""))}
      <section class="band"><div><span class="eyebrow">RECURSOS PARA CONSULTAR</span><h2>Material de apoyo</h2><p>Abre o descarga la infografía y la investigación compartidas por el equipo.</p></div>${button("Consultar documentos →", "materiales")}</section>
      <section class="band">
        <div>
          <span class="eyebrow">TÚ DECIDES CÓMO DAR EL PRIMER PASO</span>
          <h2>No necesitas tener todas las respuestas.</h2>
          <p>
            Describe lo que ocurrió con tus propias palabras. Estamos para
            orientarte.
          </p>
        </div>
        ${button("Comenzar un reporte →", "reporte")}
      </section>
    </div>`;
}
/** Construye el paso actual del reporte sin exigir inicio de sesión. */
function reportForm() {
  // d es una referencia al borrador. El condicional state.step elige uno de tres formularios sin enviar aún el reporte.
  // En las plantillas: map crea opciones, join elimina comas y los ternarios añaden checked/hidden/aria-current según el estado.
  const d = state.draft;
  return /* HTML */ `<div class="container">
    ${head("Nuevo reporte", "Tres pasos para compartir lo ocurrido. No necesitas iniciar sesión.")}
    <ol class="steps">
      ${["Tipo de situación", "Ubicación y fecha", "Descripción y envío"].map((s, i) => `<li class="${i + 1 === state.step ? "active" : ""}" ${i + 1 === state.step ? 'aria-current="step"' : ""}><b>${i + 1}</b>${s}</li>`).join("")}
    </ol>
    <div class="two-col">
      <form id="report-form" class="card">
        ${/* Ternario encadenado: selecciona tipo, ubicación o descripción según el paso; no envía datos todavía. */ state.step === 1 ? `<h2>¿Qué situación quieres reportar?</h2><p class="muted">Elige la opción que más se acerque. Si tienes dudas, selecciona «Otra / No lo sé».</p><div class="category-grid">${types.map((t) => `<label class="category"><input type="radio" name="type" value="${t}" required ${d.type === t ? "checked" : ""}>${t}</label>`).join("")}</div><label class="check"><input type="checkbox" name="urgent" ${d.urgent ? "checked" : ""}>¿Hay peligro inmediato o la situación sigue ocurriendo?</label>${assessmentForm(d)}<div class="notice warning">Si estás en peligro inmediato, llama al <a href="tel:911"><b>911</b></a>. Este reporte no activa una respuesta de emergencia.</div>` : state.step === 2 ? `<h2>¿Dónde y cuándo ocurrió?</h2><p class="muted">Una ubicación general es suficiente. La dirección exacta es opcional.</p><div class="field-grid"><label>Estado<input value="Estado de México" readonly></label><label>Municipio<input name="zone" value="${esc(d.zone)}" required maxlength="120" placeholder="Ej. Chimalhuacán"></label><label>Fecha del suceso<input type="date" name="date" value="${esc(d.date)}" max="${localDate()}" required></label><label>Zona o referencia (opcional)<input name="location" value="${esc(d.location || "")}" maxlength="300" placeholder="Colonia o lugar de referencia"></label></div>${locationFields(d)}` : `<h2>Cuéntanos qué sucedió</h2><label>Descripción de la situación<textarea name="description" required minlength="20" maxlength="12000" placeholder="Describe qué ocurrió. Evita incluir datos que no sean necesarios.">${esc(d.description)}</textarea></label><label class="check"><input type="checkbox" name="anonymous" ${d.anonymous ? "checked" : ""}>Enviar sin datos personales (no se vincula a tu cuenta).</label><div id="contact-field" ${d.anonymous ? "hidden" : ""}><label>Medio de contacto seguro (opcional)<input name="contact" value="${esc(d.contact || "")}" maxlength="300" placeholder="Indica solo un medio seguro para ti"></label>${/* La cuenta habilita herramientas opcionales, nunca el permiso para enviar el reporte. */ state.user ? "<small>El reporte identificado se mostrará en «Mis reportes».</small>" : "<small>Puedes proporcionar contacto sin crear una cuenta.</small>"}</div><label>Evidencias (opcionales)<input type="file" id="files" multiple accept=".jpg,.jpeg,.png,.pdf,.mp3,.wav,.mp4"></label><small>Hasta 5 archivos de 15 MB cada uno: JPG, PNG, PDF, MP3, WAV o MP4. Compartir evidencia no es obligatorio. Revisa que los archivos no revelen datos personales que quieras reservar.</small><p id="file-list" class="muted">${/* map escapa cada nombre; join separa los archivos seleccionados con comas. */ state.files.map((f) => esc(f.name)).join(", ")}</p><div class="notice">Resumen: ${esc(d.type)} · ${esc(d.zone)} · ${esc(d.date)}. Puedes volver para corregirlo.</div><label class="check"><input name="consent" type="checkbox" required ${d.consent ? "checked" : ""}><span>He leído el <a href="#privacidad" target="_blank">aviso de privacidad</a> y acepto que el reporte se guarde para su revisión. Entiendo que no es una denuncia oficial.</span></label>`}${errors()}
        <div class="form-actions">
          <div>
            ${/* Muestra Volver únicamente después del primer paso. */ state.step > 1 ? '<button class="btn secondary" type="button" data-action="report-back">← Volver</button>' : ""}${state.user ? '<button class="text-button" type="button" data-action="save-draft">Guardar borrador</button>' : ""}
          </div>
          <button class="btn" type="submit">
            ${state.step < 3 ? "Continuar →" : "Enviar reporte →"}
          </button>
        </div>
      </form>
      <aside class="aside-note">
        ${icon("shield")}
        <h3>Tu privacidad va primero</h3>
        <p>
          Tú decides qué compartir. No pedimos nombre, correo ni una cuenta para
          recibir tu reporte.
        </p>
        <div class="notice">
          <b>Guarda tu folio y clave</b><br />Te permitirán consultar el
          seguimiento sin iniciar sesión.
        </div>
        <a href="#ayuda">¿Cómo funciona? →</a>
      </aside>
    </div>
  </div>`;
}
// Obtiene la fecha local del navegador para limitar el calendario. Flask valida también la fecha con la zona de México.
function localDate() {
  const d = new Date();
  // getMonth empieza en 0, por eso suma 1; padStart completa mes y día con cero para formar AAAA-MM-DD.
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
/** Conserva los campos en memoria al avanzar o retroceder entre pasos. */
function captureDraft() {
  const f = $("#report-form");
  if (!f) return;
  // Lee los campos del paso visible en pares nombre/valor y los convierte a un objeto JavaScript.
  const d = Object.fromEntries(new FormData(f));
  // Mezcla esos campos en el borrador existente: conserva los valores de los otros pasos que ahora no están en pantalla.
  Object.assign(state.draft, d);
  // checked devuelve true/false; FormData no produce por sí solo los booleanos que exige la API.
  if (state.step === 1) {
    state.draft.urgent = f.elements.urgent.checked;
    state.draft.assessment = Object.fromEntries(Object.keys(questions).map(key => [key, f.elements[`assessment_${key}`].checked]));
    Object.keys(questions).forEach(key => delete state.draft[`assessment_${key}`]);
  }
  if (state.step === 2) {
    state.draft.latitude = d.latitude === "" ? null : Number(d.latitude);
    state.draft.longitude = d.longitude === "" ? null : Number(d.longitude);
  }
  if (state.step === 3) {
    state.draft.anonymous = f.elements.anonymous.checked;
    state.draft.consent = f.elements.consent.checked;
  }
}
/** Presenta el folio y la clave después de confirmar que el servidor guardó el reporte. */
function receipt() {
  if (!state.receipt)
    return empty(
      "No hay un acuse en esta sesión.",
      button("Consultar con folio", "seguimiento"),
    );
  const r = state.receipt;
  return /* HTML */ `<div class="container receipt">
    <div class="card">
      <div class="success-icon">✓</div>
      <h1>Tu reporte fue recibido.</h1><p>Prioridad inicial: ${esc(r.risk || "Pendiente de evaluación")} · Estado: ${esc(r.status)}</p>
      <p>Se guardó en Centinela Digital y está pendiente de revisión.</p>
      <div class="receipt-code">
        <small>FOLIO</small><b>${esc(r.id)}</b><br /><small
          >CLAVE PRIVADA DE SEGUIMIENTO</small
        ><br /><code>${esc(r.token)}</code>
      </div>
      <div class="notice warning">
        Guarda ambos datos en un lugar seguro. La clave se muestra en este acuse
        y no se puede recuperar si la pierdes. No la compartas.
      </div>
      ${r.uploadErrors?.length ? `<div class="error">El reporte sí se guardó, pero algunas evidencias no se cargaron:<ul>${r.uploadErrors.map((e) => `<li>${esc(e)}</li>`).join("")}</ul>Conserva tu folio. Puedes reintentar desde el seguimiento.</div>` : ""}
      <div class="actions">
        <button class="btn" data-action="download-receipt">
          Descargar acuse</button
        ><button class="btn secondary" data-action="print">
          Imprimir / guardar PDF</button
        ><button class="btn secondary" data-action="track-receipt">
          Ver seguimiento
        </button>
      </div>
      <small
        >Este acuse confirma el registro en la plataforma, no la recepción por
        una autoridad.</small
      >
    </div>
  </div>`;
}
function tracking() {
  return /* HTML */ `<div class="container">
    ${head("Consulta tu seguimiento", "Tu folio y clave privada son suficientes. No necesitas una cuenta.")}
    <form class="card" id="track-form">
      <div class="field-grid">
        <label
          >Folio del reporte<input
            name="id"
            required
            maxlength="32"
            placeholder="CD-2026-…"
            value="${esc(state.tracked?.id || "")}" /></label
        ><label
          >Clave privada<input
            name="token"
            type="password"
            required
            maxlength="64"
            autocomplete="off"
            placeholder="La clave que recibiste en tu acuse"
        /></label>
      </div>
      ${errors()}<button class="btn">Consultar reporte</button>
    </form>
    <div id="track-result">${state.tracked ? trackingDetail() : ""}</div>
  </div>`;
}
// Compone el historial y las acciones según el estado del caso. Las evidencias y notas administrativas tienen permisos propios en Flask.
function trackingDetail() {
  const r = state.tracked;
  return /* HTML */ `<div class="section two-col">
    <article class="card">
      <span class="eyebrow">${esc(r.id)}</span>
      <h2>Estado de tu reporte ${status(r.status)}</h2>
      <p>${esc(r.type)} · ${esc(r.zone)} · ${esc(r.report_date)}</p>
      <h3>Historial de atención</h3>
      <ul class="timeline">
        ${r.timeline.map((t) => `<li><h3>${esc(t.title)}</h3><p>${esc(t.detail)}</p><small>${esc(t.event_time)}</small></li>`).join("")}
      </ul>
      ${r.route ? `<div class="notice">Orientación registrada: ${esc(r.route)}. Consulta el directorio para contactar a la institución.</div>` : ""}
      <details>
        <summary>Ver información enviada</summary>
        <p style="white-space:pre-wrap">${esc(r.description)}</p>
        <p>${r.files.length} evidencia(s) guardada(s).</p>
      </details>
      ${r.status !== "Cerrado" ? `<form id="more-files"><label>Añadir evidencia (opcional)<input name="file" type="file" required accept=".jpg,.jpeg,.png,.pdf,.mp3,.wav,.mp4"></label><button class="btn secondary small">Subir evidencia</button></form>` : `<h3>¿Cómo fue tu experiencia?</h3><form id="feedback-form"><label>Valoración<select name="score" required><option value="">Selecciona</option>${[1, 2, 3, 4, 5].map((n) => `<option>${n}</option>`).join("")}</select></label><label>Comentario (opcional)<textarea name="comment" maxlength="1000"></textarea></label><button class="btn">Enviar valoración</button></form>`}
    </article>
    <aside class="aside-note">
      <h3>Información útil</h3>
      <p>
        El estado cambia cuando administración registra una acción. La
        plataforma no garantiza un plazo de respuesta.
      </p>
      ${["Nuevo", "En proceso"].includes(r.status) ? '<button class="btn secondary small" data-action="confirm-cancel">Retirar este reporte</button><div id="cancel-confirm"></div>' : ""}<a
        class="source"
        href="#directorio"
        >Ver recursos de apoyo →</a
      >
    </aside>
  </div>`;
}
// Los parámetros distinguen registro, acceso ciudadano y acceso administrativo usando un formulario común.
function login(register = false, admin = false) {
  return /* HTML */ `<div class="container">
    <div class="auth-layout">
      <aside class="auth-aside">
        <span class="badge"
          >${admin ? "ADMINISTRACIÓN" : "CUENTA OPCIONAL"}</span
        >
        <h2>
          ${admin ? "Un espacio de atención responsable." : "Tu espacio, a tu ritmo."}
        </h2>
        <p>
          ${admin ? "Gestiona reportes, registra acciones y da seguimiento a cada caso." : "Guarda borradores y consulta tus reportes identificados desde un solo lugar."}
        </p>
        <div class="notice">
          Reportar siempre es gratuito y no requiere cuenta.
        </div>
        ${button("Reportar sin cuenta", "reporte", "secondary")}
      </aside>
      <form
        class="auth-main"
        id="auth-form"
        data-register="${register}"
        data-admin="${admin}"
      >
        <h2>
          ${register ? "Crear una cuenta" : "Iniciar sesión"}
        </h2>
        <p class="muted">
          ${register ? "Solo para funciones adicionales." : "Introduce los datos de tu cuenta."}
        </p>
        ${register ? '<label>Nombre<input name="name" required minlength="2" maxlength="120" autocomplete="name"></label>' : ""}<label
          >Correo electrónico<input
            name="email"
            type="email"
            required
            autocomplete="username"
            ${admin ? 'autocomplete="username"' : ""} /></label
        ><label
          >Contraseña<input
            name="password"
            type="password"
            required
            ${register ? 'minlength="12"' : ""}
            maxlength="200"
            autocomplete="${register ? "new-password" : "current-password"}" /></label
        >${register ? "<small>Utiliza al menos 12 caracteres.</small>" : ""}${errors()}
        <div class="actions">
          <button class="btn">${register ? "Crear cuenta" : "Entrar"}</button>
        </div>
        ${!register ? "<p>Ciudadanía, especialistas y administración ingresan con su correo y contraseña desde cualquier computadora.</p>" : ""}
        ${!admin ? `<p>${register ? '¿Ya tienes cuenta? <a href="#login">Inicia sesión</a>' : '¿No tienes cuenta? <a href="#registro">Regístrate</a>'}</p>` : ""}<a
          href="#recuperar"
          >Necesito recuperar mi acceso →</a
        >
      </form>
    </div>
  </div>`;
}
function directory() {
  return /* HTML */ `<div class="container">
    ${head("Encuentra apoyo cerca de ti", "Directorio de recursos oficiales del Estado de México y Chimalhuacán.")}
    <div class="notice warning">
      En una emergencia, llama al <a href="tel:911"><b>911</b></a
      >. Los teléfonos abren la aplicación de llamadas de tu dispositivo.
    </div>
    ${securityMap()}
    <h2>Teléfonos de apoyo y emergencia</h2>
    <label
      >Buscar por institución, municipio o servicio<input
        id="directory-search"
        type="search"
        placeholder="Ej. Chimalhuacán, orientación, policía"
    /></label>
    <div class="type-grid" id="directory-results">
      ${state.directory.map(phoneCard).join("")}
    </div>
  </div>`;
}
// Convierte los contenidos del catálogo en tarjetas; esc protege sus textos y safeURL limita sus fuentes a HTTPS.
function prevention() {
  return /* HTML */ `<div class="container">
    ${head("Reconocer la violencia es el primer paso", "La violencia no siempre es visible. Puede ocurrir en casa, en la comunidad, en el trabajo o en internet.")}
    <div class="band">
      <div>
        <h2>No es tu culpa. No tienes que normalizarlo.</h2>
        <p>
          Si algo te hace sentir en riesgo, puedes buscar apoyo aunque no sepas
          cómo nombrarlo.
        </p>
      </div>
      ${button("Encontrar apoyo", "directorio")}
    </div>
    <div class="type-grid section">
      ${state.content.map((c, i) => `<article class="card type-card">${icon(i % 2 ? "heart" : "shield")}<h2>Violencia ${esc(c.title.toLowerCase())}</h2><p>${esc(c.description)}</p><a class="source" href="${safeURL(c.source_url)}" target="_blank" rel="noopener noreferrer">Consultar fuente oficial ↗</a></article>`).join("")}
    </div>
    <div class="card prose">
      <h2>Un primer paso seguro</h2>
      <p>
        Si puedes hacerlo sin aumentar el riesgo, busca a una persona de
        confianza y consulta los recursos de apoyo. No necesitas reunir
        evidencias para enviar un reporte en esta plataforma.
      </p>
      <p>
        En dispositivos compartidos, cierra tu sesión y evita guardar el acuse
        donde otras personas puedan verlo. El botón «Salir rápido» cambia la
        página, pero no borra el historial del navegador.
      </p>
      ${button("Quiero reportar", "reporte")}
    </div>
  </div>`;
}
function help() {
  return /* HTML */ `<div class="container prose">
    ${head("Estamos para orientarte", "Conoce cómo usar Centinela Digital.")}
    <div class="card">
      ${[
        [
          "¿Necesito una cuenta para reportar?",
          "No. El formulario, el directorio y la consulta con folio y clave están abiertos a cualquier persona.",
        ],
        [
          "¿Cómo hago un reporte?",
          "1. Elige el tipo de situación. 2. Indica municipio y fecha. 3. Describe lo ocurrido, revisa el aviso y envía. Recibirás un folio y una clave privada.",
        ],
        [
          "¿Para qué sirve una cuenta?",
          "Permite guardar un borrador, consultar tus reportes identificados y ver notificaciones. Los reportes anónimos no se vinculan a tu cuenta.",
        ],
        [
          "¿Esto es una denuncia oficial?",
          "No. Es un registro en un proyecto académico. No envía información a la policía ni garantiza una intervención. En una emergencia llama al 911.",
        ],
        [
          "¿Qué pasa si pierdo mi clave?",
          "Por privacidad no se puede recuperar la clave de un reporte anónimo. Guarda tu acuse en un lugar seguro.",
        ],
        [
          "¿Puedo retirar mi reporte?",
          "Sí, desde su seguimiento, antes de que sea canalizado o cerrado. El retiro cierra el caso; no elimina automáticamente los registros.",
        ],
        [
          "¿Qué hace Salir rápido?",
          "Reemplaza esta página por un buscador y descarta los datos del formulario en memoria. No borra el historial ni los archivos descargados.",
        ],
      ]
        .map(
          ([q, a]) => `<details><summary>${q}</summary><p>${a}</p></details>`,
        )
        .join("")}
      <div class="actions">
        ${button("Comenzar reporte", "reporte")}${button("Solicitar soporte", "soporte", "secondary")}
      </div>
    </div>
  </div>`;
}
function privacy() {
  return /* HTML */ `<div class="container prose">
    ${head("Privacidad y uso responsable", "Información del proyecto académico · versión 1 de noviembre de 2026")}
    <div class="card">
      <h2>Qué se guarda</h2>
      <p>
        El reporte incluye la situación, fecha, municipio y los datos opcionales
        que decidas compartir. La opción sin datos personales no asocia el
        reporte a tu cuenta ni guarda el contacto. La descripción y los archivos
        pueden contener información que te identifique: revísalos antes de
        enviarlos.
      </p>
      <h2>Quién puede acceder</h2>
      <p>
        El administrador puede revisar reportes y evidencias para gestionar su
        atención. Una cuenta ciudadana solo consulta sus reportes identificados.
        Para consultar un reporte sin cuenta se necesita el folio y la clave
        privada.
      </p>
      <h2>Sesión y almacenamiento</h2>
      <p>
        Se utiliza una cookie técnica para la sesión y protección del
        formulario. La aplicación no agrega analítica ni guarda direcciones IP
        en los reportes. El proveedor de alojamiento puede mantener registros
        técnicos; la configuración del servidor debe revisarse antes de recibir
        información real.
      </p>
      <h2>Alcance de esta versión</h2>
      <p>
        Este proyecto no está conectado a servicios de emergencia ni a
        instituciones receptoras. Utiliza información ficticia durante las
        pruebas. Antes de abrirlo a casos reales, el responsable debe definir
        los plazos de conservación, identidad y domicilio del responsable,
        procedimiento de derechos, cifrado, respaldos y protocolos de atención.
      </p>
      <h2>Solicitudes sobre tus datos</h2>
      <p>
        Puedes registrar una solicitud para revisión administrativa. Este canal
        no sustituye un procedimiento oficial ni verifica tu identidad
        automáticamente.
      </p>
      ${button("Enviar solicitud sobre mis datos", "derechos", "secondary")}
    </div>
  </div>`;
}
// Genera casillas data-pref que app.js relaciona con clases CSS y guarda como preferencias visuales.
function accessibility() {
  return /* HTML */ `<div class="container prose">
    ${head("Una experiencia a tu medida", "Ajusta la lectura. Los cambios se aplican a todas las pantallas.")}
    <div class="card">
      <h2>Preferencias de lectura</h2>
      <label class="check"
        ><input
          type="checkbox"
          data-pref="large"
          ${document.body.classList.contains("large") ? "checked" : ""}
        />Texto más grande</label
      ><label class="check"
        ><input
          type="checkbox"
          data-pref="contrast"
          ${document.body.classList.contains("contrast") ? "checked" : ""}
        />Mayor contraste</label
      ><label class="check"
        ><input
          type="checkbox"
          data-pref="dark"
          ${document.body.classList.contains("dark") ? "checked" : ""}
        />Modo oscuro</label
      >
      <p>
        Puedes recorrer los controles con Tab y activarlos con Enter. Los
        carruseles no avanzan automáticamente y respetamos la preferencia de
        movimiento reducido.
      </p>
      <div class="notice">
        Idioma disponible: español. Las traducciones a otros idiomas requieren
        revisión y no se simulan en esta versión.
      </div>
    </div>
  </div>`;
}
// kind decide el título y el tipo de solicitud enviado. No hay envío automático de correos de recuperación.
function requestForm(kind) {
  return /* HTML */ `<div class="container prose">
    ${head(kind === "Recuperar acceso" ? "Recuperar acceso" : kind === "Datos personales" ? "Solicitud sobre tus datos" : "Soporte y orientación", "Envía una solicitud a administración. No es un canal de emergencia.")}
    ${kind === "Recuperar acceso" ? passwordForm(true) : ""}
    <form class="card" id="request-form" data-kind="${kind}">
      <label
        >Correo para contacto<input
          name="contact"
          type="email"
          required
          maxlength="254" /></label
      ><label
        >Describe tu solicitud<textarea
          name="message"
          required
          minlength="10"
          maxlength="4000"
          placeholder="No compartas contraseñas ni detalles sensibles del caso."
        ></textarea></label
      >${kind === "Recuperar acceso" ? '<div class="notice">La recuperación requiere revisión manual de identidad. No se envía un enlace de recuperación automático.</div>' : ""}${errors()}<button
        class="btn"
      >
        Enviar solicitud
      </button>
    </form>
  </div>`;
}

/** Biblioteca independiente del inicio de sesión y de los catálogos MySQL. */
async function materials() {
  const { items } = await api("/materials");
  return `<div class="container">
    ${head("Material de apoyo", "Consulta y descarga los documentos compartidos por el equipo de Centinela Digital. No necesitas una cuenta.")}
    <div class="material-grid">${items.map((doc) => `<article class="card material-card">
      <span class="eyebrow">DOCUMENTO PDF · ${(doc.size_bytes / 1024 / 1024).toFixed(1)} MB</span>
      <h2>${esc(doc.title)}</h2><p>${esc(doc.description)}</p>
      <p class="muted material-filename">${esc(doc.original_name)}</p>
      <div class="actions"><a class="btn" href="${esc(doc.url)}" target="_blank" rel="noopener noreferrer">Abrir PDF <span class="sr-only">${esc(doc.title)} (nueva pestaña)</span> ↗</a>
      <a class="btn secondary" href="${esc(doc.download_url)}">Descargar PDF <span class="sr-only">${esc(doc.title)}</span> ↓</a></div>
    </article>`).join("")}</div>
  </div>`;
}

export {
  materials,
  home,
  reportForm,
  localDate,
  captureDraft,
  receipt,
  tracking,
  trackingDetail,
  login,
  directory,
  prevention,
  help,
  privacy,
  accessibility,
  requestForm,
};
