// Estado en memoria, cliente HTTP y componentes visuales reutilizables.
"use strict";
import { directoryAddress } from "./security-locations.js";
const API = "/api";
// Función flecha: $ busca el primer elemento HTML que coincide con un selector CSS, como #main.
const $ = (s) => document.querySelector(s);
// Escapa texto antes de insertarlo en HTML. ?? usa texto vacío solo para null/undefined; no descarta 0 ni false.
// La expresión regular busca &, <, > y comillas; el diccionario los cambia por entidades HTML para no ejecutar etiquetas.
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
// Estos textos son instrucciones SVG: M mueve el punto, L dibuja líneas y otras letras definen curvas del icono.
const paths = {
  shield: "M12 3 4 6v6c0 5 8 9 8 9s8-4 8-9V6l-8-3Z M8 12l3 3 5-6",
  report: "M7 3h10v18H5V3h2 M8 8h6 M8 12h8 M8 16h5",
  search: "M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14 M15 15l6 6",
  heart: "M20 5c-3-3-7-1-8 2-1-3-5-5-8-2-4 4 1 9 8 15 7-6 12-11 8-15Z",
  phone: "M7 3H3c0 10 8 18 18 18v-5l-5-2-2 3c-4-2-5-4-7-7l3-2-3-5Z",
  book: "M12 5v16 M12 5C8 2 4 3 2 4v15c4-1 7 0 10 2 3-2 6-3 10-2V4c-3-1-6-2-10 1Z",
};
// La plantilla entre comillas invertidas genera HTML. ${...} inserta una expresión; || elige el escudo si falta el icono.
const icon = (name = "shield") =>
  `<span class="icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="${paths[name] || paths.shield}"/></svg></span>`;
const types = [
  "Física",
  "Psicológica",
  "Sexual",
  "Económica",
  "Patrimonial",
  "Digital",
  "Acoso",
  "Amenazas",
  "Otra / No lo sé",
];
// Estado compartido en memoria entre pantallas: no es la base de datos ni se conserva al recargar la página.
let state = {
  user: null,
  csrf: "",
  directory: [],
  content: [],
  draft: {
    type: "",
    zone: "Chimalhuacán",
    date: "",
    description: "",
    anonymous: true,
  },
  step: 1,
  files: [],
  receipt: null,
  tracked: null,
  trackToken: "",
  adminReport: null,
};

/** Envía solicitudes al servidor con cookie y token CSRF; convierte los fallos en mensajes legibles. */
async function api(path, method = "GET", data) {
  // credentials: same-origin envía la cookie únicamente a nuestro mismo sitio; headers guarda cabeceras HTTP.
  const options = { method, credentials: "same-origin", headers: {} };
  // Incluye la clave CSRF en los cambios para que Flask pueda validar la solicitud, incluso sin cuenta.
  if (method !== "GET") options.headers["X-CSRF-Token"] = state.csrf;
  // instanceof identifica formularios con archivos. El navegador genera su Content-Type multipart y su separador automáticamente.
  if (data instanceof FormData) options.body = data;
  else if (data !== undefined) {
    options.headers["Content-Type"] = "application/json";
    // stringify convierte un objeto JavaScript en texto JSON para que Flask pueda leerlo con request.get_json.
    options.body = JSON.stringify(data);
  }
  let res;
  try {
    // fetch hace la solicitud HTTP; await espera la respuesta sin bloquear la interacción de toda la página.
    res = await fetch(API + path, options);
  } catch {
    throw Error(
      "No hay conexión con el servidor. Tu formulario permanece en esta pantalla.",
    );
  }
  let json;
  try {
    // Convierte el cuerpo JSON de la respuesta a un objeto JavaScript; puede fallar si el servidor devuelve HTML.
    json = await res.json();
  } catch {
    throw Error(
      "El servidor no devolvió una respuesta válida. Comprueba Flask y la base de datos.",
    );
  }
  // fetch no lanza una excepción por un 403 o 500; ok permite detectarlo y mostrar el mensaje enviado por Flask.
  if (!res.ok) throw Error(json.error || "No se pudo completar la operación.");
  return json;
}
const button = (label, href, cls = "") =>
  `<a class="btn ${cls}" href="#${href}">${label}</a>`;
function toast(text) {
  $("#toast").textContent = text;
  $("#toast").classList.add("show");
  // La función flecha se ejecuta después de 5000 milisegundos para ocultar el aviso temporal.
  setTimeout(() => $("#toast").classList.remove("show"), 5000);
}
function head(
  title,
  subtitle,
  over = "CENTINELA DIGITAL / ATENCIÓN Y ORIENTACIÓN",
) {
  return /* HTML */ `<div class="page-head">
    <div class="eyebrow">${over}</div>
    <h1>${title}</h1>
    <p>${subtitle}</p>
  </div>`;
}
function empty(text, action = "") {
  return /* HTML */ `<div class="empty">
    ${icon("report")}
    <p>${text}</p>
    ${action}
  </div>`;
}
// El condicional ? : dentro de la plantilla elige una clase CSS según el estado; esc evita interpretar el texto como HTML.
function status(text) {
  return /* HTML */ `<span
    class="status ${text === "Cerrado" ? "closed" : text === "Urgente" ? "urgent" : ""}"
    >${esc(text)}</span
  >`;
}
function errors() {
  return '<div class="error" role="alert" id="form-error"></div>';
}
/** Muestra las opciones de navegación según la sesión actual. */
function nav() {
  // hash contiene #inicio; slice(1) quita # y || usa inicio cuando no hay ruta.
  const route = location.hash.slice(1) || "inicio";
  // Construye el menú: el condicional muestra enlaces según la sesión y el rol. La autorización real se comprueba en Flask.
  $("#nav").innerHTML =
    `<a class="${route === "inicio" ? "active" : ""}" href="#inicio">Inicio</a><a href="#directorio">Encontrar apoyo</a><a href="#prevencion">Conoce la violencia</a><a href="#violentometro"${["violentometro", "violentometro/en"].includes(route) ? ' class="active" aria-current="page"' : ""}>Violentómetro</a><a class="${route === "materiales" ? "active" : ""}" href="#materiales">Material de apoyo</a><a href="#seguimiento">Seguimiento</a>${state.user ? `<a class="btn secondary" href="#${["admin", "moderador", "especialista"].includes(state.user.role) ? "admin" : "cuenta"}">${state.user.role === "especialista" ? "Mis casos" : ["admin", "moderador"].includes(state.user.role) ? "Administración" : "Mi cuenta"}</a><button class="text-button" data-action="logout">Salir</button>` : `<a class="btn secondary" href="#login">Mi cuenta <span aria-hidden="true">↗</span></a>`}`;
}
// d es una institución. replace(/[^+\d]/g, "") deja solo + y dígitos para el enlace tel:.
// noopener noreferrer evita que la página externa controle esta pestaña o reciba su dirección de procedencia.
function phoneCard(d) {
  if (!d.phone) return `<article class="card phone-card"><span class="eyebrow">${esc(d.region)}</span><h3>${esc(d.name)}</h3><address class="institution-address"><b>Dirección:</b> ${esc(directoryAddress(d))}</address><p>${esc(d.service)}</p><a class="source" href="${safeURL(d.source_url)}" target="_blank" rel="noopener noreferrer">Fuente oficial</a></article>`;
  return /* HTML */ `<article class="card phone-card">
    <span class="eyebrow">${esc(d.region)}</span>
    <h3>${esc(d.name)}</h3>
    <address class="institution-address"><b>Dirección:</b> ${esc(directoryAddress(d))}</address>
    <a class="phone-number" href="tel:${esc(d.phone.replace(/[^+\d]/g, ""))}"
      >${esc(d.phone)}</a
    >
    <p>${esc(d.service)}</p>
    <a
      class="btn secondary small"
      href="tel:${esc(d.phone.replace(/[^+\d]/g, ""))}"
      >Llamar ahora ↗</a
    ><a
      class="source"
      target="_blank"
      rel="noopener noreferrer"
      href="${safeURL(d.source_url)}"
      >Fuente oficial · verificada ${esc(d.verified_at)}</a
    >
  </article>`;
}
/** Solo admite enlaces HTTPS para las fuentes del directorio. */
function safeURL(url) {
  try {
    // URL separa las partes del enlace y lanza una excepción si es inválido; solo devolvemos direcciones HTTPS.
    const u = new URL(url);
    return u.protocol === "https:" ? esc(u.href) : "#";
  } catch {
    return "#";
  }
}
// data-scroll identifica el carrusel y data-dir su dirección; app.js lee esos atributos al pulsar una flecha.
function carousel(id, title, subtitle, items) {
  return /* HTML */ `<section class="section">
    <div class="section-head">
      <div>
        <span class="eyebrow">RECURSOS A TU ALCANCE</span>
        <h2>${title}</h2>
        <p>${subtitle}</p>
      </div>
      <div class="carousel-controls">
        <button
          class="arrow"
          data-scroll="${id}"
          data-dir="-1"
          aria-label="Ver anteriores"
        >
          ‹</button
        ><button
          class="arrow"
          data-scroll="${id}"
          data-dir="1"
          aria-label="Ver siguientes"
        >
          ›
        </button>
      </div>
    </div>
    <div
      class="carousel"
      id="${id}"
      role="region"
      aria-label="${title}"
      tabindex="0"
    >
      ${items}
    </div>
  </section>`;
}

// Exporta nombres para importarlos en otros módulos; todos comparten el mismo objeto state.
export {
  API,
  $,
  esc,
  icon,
  types,
  state,
  api,
  button,
  toast,
  head,
  empty,
  status,
  errors,
  nav,
  phoneCard,
  safeURL,
  carousel,
};

