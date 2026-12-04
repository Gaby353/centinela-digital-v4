// Punto de entrada: navegación, eventos de formularios e inicio de la aplicación.
import { bindSecurityMap } from "./views/security-map.js";
import { violenceMeter } from "./views/violence-meter.js";
import { workSummary } from "./views/work-tools.js";
import {
  $,
  state,
  api,
  nav,
  head,
  button,
  esc,
  toast,
  phoneCard,
  empty,
} from "./core.js";
import {
  home,
  reportForm,
  captureDraft,
  receipt,
  tracking,
  login,
  directory,
  prevention,
  materials,
  help,
  privacy,
  accessibility,
  requestForm,
} from "./views/public.js";
import { account } from "./views/account.js";
import { admin, reportsTable } from "./views/admin.js";

// Evita que una respuesta tardía reemplace una pantalla más reciente.
let renderVersion = 0;
// Actualiza indicadores sin interrumpir formularios ni perder textos en edición.
setInterval(async () => {
  const panel = $("#work-summary");
  const userId = state.user?.id;
  if (!panel || document.hidden || !userId) return;
  try {
    const summary = await api("/work-summary");
    if (panel.isConnected && state.user?.id === userId) panel.outerHTML = workSummary(summary);
  } catch { /* Conserva los indicadores previos ante una desconexión temporal. */ }
}, 60000);
/** Selecciona la vista de la URL y descarta respuestas de navegaciones anteriores. */
async function render() {
  // ++ incrementa el contador antes de asignarlo; esta versión identifica la navegación que acaba de comenzar.
  const version = ++renderVersion;
  const page = location.hash.slice(1) || "inicio";
  nav();
  let html;
  try {
    if (page === "inicio") html = home();
    else if (page === "reporte") html = reportForm();
    else if (page === "acuse") html = receipt();
    else if (page === "seguimiento") html = tracking();
    else if (page === "login" || page === "registro" || page === "admin-login")
      html = login(page === "registro", page === "admin-login");
    else if (page === "directorio") html = directory();
    else if (page === "prevencion") html = prevention();
    else if (page === "violentometro" || page === "violentometro/en")
      html = violenceMeter(page.endsWith("/en") ? "en" : "es");
    else if (page === "materiales") html = await materials();
    else if (page === "ayuda") html = help();
    else if (page === "privacidad") html = privacy();
    else if (page === "accesibilidad") html = accessibility();
    else if (["soporte", "derechos", "recuperar"].includes(page))
      html = requestForm(
        {
          soporte: "Soporte",
          derechos: "Datos personales",
          recuperar: "Recuperar acceso",
        }[page],
      );
    else if (["cuenta", "perfil", "notificaciones"].includes(page))
      html = await account(page);
    else if (page.startsWith("admin")) html = await admin(page);
    else
      html = `<div class="container">${head("No encontramos esta página", "Puedes volver al inicio o comenzar un reporte.")}${button("Volver al inicio", "inicio")}</div>`;
  } catch (e) {
    html = `<div class="container">${head("No pudimos cargar esta sección", "Intenta de nuevo. Si estás en peligro, llama al 911.")}<div class="error">${esc(e.message)}</div><button class="btn" data-action="retry">Reintentar</button></div>`;
  }
  // Si otra navegación comenzó mientras esperábamos a la API, descartamos esta respuesta antigua.
  if (version !== renderVersion) return;
  $("#main").innerHTML = html;
  if (page.startsWith("admin-caso/")) {
    const section = page.split("/")[2];
    const form = section === "asignar" ? $("#assignment-form") : section === "atender" ? $("#case-form") : null;
    if (form) {
      form.scrollIntoView({block: "start"});
      form.querySelector("select, input, textarea")?.focus({preventScroll: true});
    }
  }
  if (page === "directorio") bindSecurityMap();
  // ?. lee textContent solo si existe el encabezado; || pone un título alternativo. Los ? : eligen el texto según la pantalla.
  document.title = `${page.startsWith("admin") ? "Administración" : page === "inicio" ? "Tu voz merece ser escuchada" : $("#main h1")?.textContent || "Orientación"} · Centinela Digital`;
}
function download(name, text, type = "text/plain") {
  // Blob crea un archivo en memoria; createObjectURL genera una dirección temporal para descargarlo sin subirlo al servidor.
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  // Libera la dirección temporal cuando el navegador ya tuvo tiempo de iniciar la descarga.
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
/** Consulta el reporte con la clave privada o la sesión del titular. */
async function showTracked(id, token = "") {
  const res = await api("/track", "POST", { id, token });
  state.tracked = res.report;
  state.trackToken = token;
  if (location.hash === "#seguimiento") render();
  else location.hash = "seguimiento";
}
/** Centraliza el envío de formularios; deshabilita el botón y muestra los errores sin perder datos. */
async function submitHandler(e) {
  const f = e.target;
  // Ignora eventos que no proceden de un formulario HTML; este controlador escucha todo el documento.
  if (!(f instanceof HTMLFormElement)) return;
  // Evita la recarga normal del formulario: enviaremos sus datos con fetch y mantendremos la pantalla.
  e.preventDefault();
  const submit =
    f.querySelector("[type=submit]") ||
    f.querySelector("button:not([type=button])");
  if (submit) submit.disabled = true;
  const error = f.querySelector(".error");
  if (error) error.textContent = "";
  // FormData obtiene pares nombre/valor; fromEntries los convierte a un objeto. Los checkbox se leen aparte en captureDraft.
  const d = Object.fromEntries(new FormData(f));
  try {
    if (f.id === "report-form") {
      captureDraft();
      if (state.step < 3) {
        state.step++;
        render();
        window.scrollTo(0, 0);
        return;
      }
      if (
        state.files.length > 5 ||
        // some devuelve true si al menos un archivo excede 15 MiB; esta revisión visual complementa la validación obligatoria de Flask.
        state.files.some((x) => x.size > 15 * 1024 * 1024)
      )
        throw Error("Puedes adjuntar hasta cinco archivos de 15 MB cada uno.");
      const r = await api("/reports", "POST", state.draft);
      // ...r copia los campos del recibo devuelto por Flask y añade una lista para posibles fallos de evidencias.
      state.receipt = { ...r, uploadErrors: [] };
      // Sube cada evidencia después de guardar el reporte; un archivo fallido no elimina el folio ya creado.
      for (const file of state.files) {
        const fd = new FormData();
        // Añade la clave privada al formulario multipart para autorizar la evidencia sin exigir una cuenta.
        fd.append("token", r.token);
        fd.append("file", file);
        try {
          await api(`/reports/${r.id}/files`, "POST", fd);
        } catch (err) {
          state.receipt.uploadErrors.push(`${file.name}: ${err.message}`);
        }
      }
      state.draft = {
        type: "",
        zone: "Chimalhuacán",
        date: "",
        description: "",
        anonymous: true,
      };
      state.step = 1;
      state.files = [];
      if (state.user)
        try {
          await api("/draft", "DELETE");
        // Si no se logra borrar el borrador, el reporte confirmado sigue siendo válido; este fallo opcional no interrumpe el acuse.
        } catch {}
      location.hash = "acuse";
    } else if (f.id === "auth-form") {
      // dataset lee atributos data-* de HTML como texto; se compara con "true" para obtener un booleano.
      const register = f.dataset.register === "true";
      const result = await api("/auth", "POST", {
        ...d,
        operation: register ? "register" : "login",
        admin: f.dataset.admin === "true",
      });
      if (register) {
        toast("Cuenta creada. Ya puedes iniciar sesión.");
        location.hash = "login";
      } else {
        state.user = result.user;
        location.hash = ["admin", "moderador", "especialista"].includes(state.user.role) ? "admin" : "cuenta";
      }
    } else if (f.id === "track-form")
      await showTracked(d.id.trim().toUpperCase(), d.token.trim());
    else if (f.id === "more-files") {
      const fd = new FormData(f);
      fd.append("token", state.trackToken);
      await api(`/reports/${state.tracked.id}/files`, "POST", fd);
      toast("Evidencia guardada.");
      await showTracked(state.tracked.id, state.trackToken);
    } else if (f.id === "case-files") {
      await api(`/reports/${state.adminReport.id}/files`, "POST", new FormData(f));
      toast("Evidencia guardada en el expediente.");
      render();
    } else if (f.id === "feedback-form") {
      await api(`/reports/${state.tracked.id}/feedback`, "POST", {
        ...d,
        token: state.trackToken,
      });
      toast("Gracias. Tu valoración se guardó.");
    } else if (f.id === "request-form") {
      await api("/requests", "POST", { ...d, kind: f.dataset.kind });
      f.innerHTML = `<div class="notice success" role="status"><h2>Solicitud registrada</h2></div>`;
    } else if (f.id === "profile-form") {
      state.user = (await api("/profile", "PATCH", d)).user;
      toast("Perfil actualizado.");
      render();
    } else if (["password-form", "recover-password-form"].includes(f.id)) {
      if (d.password !== d.confirmation) throw new Error("Las contraseñas nuevas no coinciden.");
      await api(f.id === "password-form" ? "/profile/password" : "/password/recover", "POST", d);
      f.reset();
      state.user = (await api("/auth")).user;
      toast("Contraseña actualizada. Inicia sesión con tu nueva contraseña.");
      location.hash = "login";
    } else if (f.id === "recovery-issue-form") {
      const result = await api(`/admin/users/${Number(d.user_id)}/recovery`, "POST", {current_password: d.current_password});
      f.elements.current_password.value = "";
      $("#recovery-result").innerHTML = `<div class="notice"><b>Código de un solo uso (30 minutos)</b><p><code class="recovery-code">${esc(result.code)}</code></p><p>La persona debe abrir «Necesito recuperar mi acceso» e introducir este código. No se mostrará al salir de esta pantalla.</p></div>`;
    } else if (f.dataset.directoryEdit) {
      await api(`/admin/directory/${f.dataset.directoryEdit}`, "PATCH", d);
      state.directory = (await api("/directory")).items;
      state.directoryLoaded = true;
      toast("Institución y mapa actualizados.");
      render();
    } else if (f.dataset.referralResponse) {
      await api(`/admin/reports/${state.adminReport.id}/referrals/${f.dataset.referralResponse}/response`, "POST", d);
      toast("Respuesta institucional registrada.");
      render();
    } else if (f.id === "filter-form") {
      // URLSearchParams codifica los filtros para la URL, incluidos espacios y caracteres especiales del municipio.
      const rows = (await api("/admin/reports?" + new URLSearchParams(d)))
        .items;
      state.reportRows = rows;
      $("#reports-table").innerHTML = reportsTable(rows);
    } else if (f.id === "case-form") {
      await api("/admin/reports/" + state.adminReport.id, "PATCH", d);
      toast("Seguimiento actualizado.");
      render();
    } else if (["note-form", "referral-form", "task-form"].includes(f.id)) {
      // El objeto relaciona cada ID de formulario con el segmento del endpoint; [f.id] selecciona una entrada permitida.
      const action = {
        "note-form": "notes",
        "referral-form": "referrals",
        "task-form": "tasks",
      }[f.id];
      await api(`/admin/reports/${state.adminReport.id}/${action}`, "POST", d);
      toast("Registro guardado.");
      render();
    } else if (f.id === "routing-rule-form") {
      await api("/admin/routing-rules", "POST", {...d, institution_id: Number(d.institution_id), priority: Number(d.priority)});
      toast("Regla creada. Se aplicará a nuevos reportes.");
      render();
    } else if (f.id === "assignment-form") {
      await api(`/admin/reports/${state.adminReport.id}/assignment`, "PATCH", {specialist_id: d.specialist_id ? Number(d.specialist_id) : null});
      toast("Asignación actualizada.");
      render();
    } else if (f.id === "staff-form") {
      d.institution_id = d.institution_id ? Number(d.institution_id) : null;
      await api("/admin/users", "POST", d);
      f.reset();
      toast("Cuenta creada. La persona ya puede iniciar sesión.");
      render();
    } else if (f.id === "institution-form") {
      await api("/admin/directory", "POST", d);
      state.directory = (await api("/directory")).items;
      toast("Institución añadida.");
      render();
    }
  } catch (err) {
    if (error) error.textContent = err.message;
    else toast(err.message);
  // finally se ejecuta tanto si la operación funcionó como si falló, para volver a habilitar el botón.
  } finally {
    if (submit) submit.disabled = false;
  }
}
// Delegación de eventos: un solo listener atiende también formularios creados después con innerHTML.
document.addEventListener("submit", submitHandler);
document.addEventListener("change", async (e) => {
  const el = e.target;
  try {
    if (el.closest("#staff-form") && ["role", "specialist_type"].includes(el.name)) {
      const form = el.closest("form");
      const isSpecialist = form.elements.role.value === "especialista";
      const institutional = isSpecialist && form.elements.specialist_type.value === "institucion";
      form.elements.specialist_type.disabled = !isSpecialist;
      form.elements.specialty.required = isSpecialist;
      form.elements.specialty.disabled = !isSpecialist;
      $("#staff-institution-field").hidden = !institutional;
      form.elements.institution_id.disabled = !institutional;
      form.elements.institution_id.required = institutional;
    }
    if (el.dataset.referral) {
      el.disabled = true;
      try {
        await api(`/admin/reports/${state.adminReport.id}/referrals/${el.dataset.referral}`, "PATCH", { status: el.value });
        toast("Canalización actualizada.");
      } finally {
        await render();
      }
    }
    if (el.id === "files") {
      // ... convierte FileList en un array normal para usar map, some y for...of con las evidencias seleccionadas.
      state.files = [...el.files];
      $("#file-list").textContent = state.files.map((f) => f.name).join(", ");
    }
    if (el.name === "anonymous" && $("#contact-field"))
      $("#contact-field").hidden = el.checked;
    if (el.dataset.pref) {
      // toggle añade o quita la clase CSS según la casilla; permite activar letra grande, contraste o modo oscuro.
      document.body.classList.toggle(el.dataset.pref, el.checked);
      // Solo se guardan preferencias visuales en el navegador; aquí no se guardan expedientes, claves ni evidencias.
      localStorage.setItem(
        "cd-accessibility",
        JSON.stringify(
          ["large", "contrast", "dark"].filter((c) =>
            document.body.classList.contains(c),
          ),
        ),
      );
    }
    if (el.dataset.request) {
      await api("/admin/requests/" + el.dataset.request, "PATCH", {
        status: el.value,
      });
      toast("Estado actualizado.");
    }
  } catch (err) {
    toast(err.message);
  }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "directory-search") {
    const q = e.target.value.toLocaleLowerCase("es");
    // filter conserva instituciones cuyo nombre, región o servicio contengan la búsqueda; se comparan en minúsculas.
    const rows = state.directory.filter((d) =>
      `${d.name} ${d.region} ${d.service}`.toLocaleLowerCase("es").includes(q),
    );
    $("#directory-results").innerHTML =
      // map genera una tarjeta por institución y join une el HTML; || muestra el mensaje vacío cuando no hay resultados.
      rows.map(phoneCard).join("") ||
      empty("No se encontraron recursos con esa búsqueda.");
  }
});
document.addEventListener("click", async (e) => {
  // closest encuentra el botón aunque se haya pulsado un icono dentro de él; si no hay botón, no hace nada.
  const b = e.target.closest("button");
  if (!b) return;
  try {
    if (b.dataset.scroll) {
      const c = document.getElementById(b.dataset.scroll);
      c.scrollBy({
        // Convierte la dirección textual a número y desplaza el carrusel un 80 % de su anchura visible.
        left: Number(b.dataset.dir) * c.clientWidth * 0.8,
        // matchMedia consulta la preferencia del sistema de reducir movimiento y evita animaciones cuando está activada.
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "instant"
          : "smooth",
      });
    }
    if (b.dataset.trackId) await showTracked(b.dataset.trackId);
    if (b.dataset.read) {
      await api("/notifications/" + b.dataset.read, "PATCH", {});
      render();
    }
    if (b.dataset.user) {
      await api("/admin/users/" + b.dataset.user, "PATCH", {
        active: b.dataset.active === "1",
      });
      render();
    }
    if (b.dataset.task) {
      await api("/admin/tasks/" + b.dataset.task, "PATCH", {
        done: b.dataset.done === "1",
      });
      render();
    }
    if (b.dataset.routingRule) {
      b.disabled = true;
      try {
        await api(`/admin/routing-rules/${b.dataset.routingRule}`, "PATCH", {active: b.dataset.active === "1"});
        await render();
      } finally { b.disabled = false; }
    }
    const a = b.dataset.action;
    if (a === "clear-location") {
      const form = b.closest("form");
      form.elements.latitude.value = "";
      form.elements.longitude.value = "";
      document.getElementById("location-status").textContent = "Coordenadas eliminadas.";
    }
    if (a === "incident-location") {
      const form = b.closest("form");
      const message = document.getElementById("location-status");
      if (!navigator.geolocation || !window.isSecureContext) throw Error("La ubicación requiere HTTPS y permiso del navegador. Puedes indicar coordenadas manualmente.");
      b.disabled = true;
      message.textContent = "Solicitando ubicación…";
      navigator.geolocation.getCurrentPosition(position => {
        if (form.isConnected) {
          form.elements.latitude.value = position.coords.latitude.toFixed(7);
          form.elements.longitude.value = position.coords.longitude.toFixed(7);
          message.textContent = "Confirma que esta ubicación corresponde al incidente antes de enviar.";
        }
        b.disabled = false;
      }, () => {
        message.textContent = "No se obtuvo la ubicación. Puedes escribirla manualmente o continuar sin coordenadas.";
        b.disabled = false;
      }, {enableHighAccuracy: false, timeout: 10000, maximumAge: 0});
    }
    if (a === "accept-case") {
      b.disabled = true;
      try {
        await api(`/admin/reports/${state.adminReport.id}/accept`, "POST", {});
        toast("Aceptaste la atención del caso.");
        await render();
      } finally { b.disabled = false; }
    }
    if (a === "retry") render();
    if (a === "report-back") {
      captureDraft();
      state.step--;
      render();
    }
    if (a === "save-draft") {
      captureDraft();
      await api("/draft", "PUT", state.draft);
      toast(
        "Borrador guardado en tu cuenta. Los archivos se adjuntan al enviar.",
      );
    }
    if (a === "load-draft") {
      const r = await api("/draft");
      if (!r.draft) {
        toast("Aún no tienes un borrador guardado.");
        return;
      }
      state.draft = r.draft;
      state.step = 1;
      location.hash = "reporte";
    }
    if (a === "logout") {
      await api("/auth", "DELETE");
      state.user = null;
      state.tracked = null;
      state.trackToken = "";
      state.receipt = null;
      state.adminReport = null;
      state.files = [];
      state.draft = {
        type: "",
        zone: "Chimalhuacán",
        date: "",
        description: "",
        anonymous: true,
      };
      // Después del cierre pedimos una nueva clave CSRF de visitante, para poder reportar sin iniciar otra sesión.
      const auth = await api("/auth");
      state.csrf = auth.csrf;
      toast("Sesión cerrada.");
      location.hash = "inicio";
      render();
    }
    if (a === "print") window.print();
    if (a === "download-receipt") {
      const r = state.receipt;
      download(
        "acuse-" + r.id + ".txt",
        `CENTINELA DIGITAL\nAcuse de registro\nFolio: ${r.id}\nClave privada: ${r.token}\nEstado: Nuevo\nConserva ambos datos. No compartas la clave.\nEste registro no es una denuncia oficial ni activa servicios de emergencia.\n${r.uploadErrors?.length ? "Evidencias no cargadas: " + r.uploadErrors.join("; ") : ""}`,
      );
    }
    if (a === "track-receipt")
      await showTracked(state.receipt.id, state.receipt.token);
    if (a === "confirm-cancel")
      $("#cancel-confirm").innerHTML =
        '<div class="notice warning">¿Deseas cerrar este reporte? El registro se conserva.<button class="btn danger small" data-action="cancel-report">Sí, retirar reporte</button></div>';
    if (a === "cancel-report") {
      await api(`/reports/${state.tracked.id}/cancel`, "POST", {
        token: state.trackToken,
      });
      toast("Reporte retirado.");
      await showTracked(state.tracked.id, state.trackToken);
    }
    if (a === "export-csv") {
      // Prepara una celda CSV: ?? evita valores vacíos, la primera regex neutraliza posibles fórmulas y la segunda duplica comillas.
      const cell = (v) =>
        '"' +
        String(v ?? "")
          .replace(/^[=+@-]/, "'$&")
          .replace(/"/g, '""') +
        '"';
      download(
        "reportes-centinela.csv",
        // Esta marca Unicode ayuda a hojas de cálculo a reconocer UTF-8 y mostrar correctamente los acentos del CSV.
        "\uFEFF" +
          [
            [
              "Folio",
              "Tipo",
              "Municipio",
              "Fecha",
              "Prioridad",
              "Estado",
              "Responsable",
            ],
            // Expande las filas de reportes debajo de la cabecera; el map interno conserva el orden de sus columnas.
            ...state.reportRows.map((r) => [
              r.id,
              r.type,
              r.zone,
              r.report_date,
              r.risk,
              r.status,
              r.owner,
            ]),
          ]
            // Escapa cada celda y las une con comas; el join siguiente separa las filas con saltos de línea Windows.
            .map((row) => row.map(cell).join(","))
            .join("\r\n"),
        "text/csv;charset=utf-8",
      );
    }
  } catch (err) {
    toast(err.message);
  }
});
$("#quick-exit").addEventListener("click", () => {
  // Recorre las claves y borra el estado de la interfaz en memoria; no elimina datos de MySQL ni el historial del navegador.
  Object.keys(state).forEach((key) => delete state[key]);
  // Sale del sitio reemplazando esta entrada del historial; no borra visitas anteriores.
  location.replace("https://www.google.com");
});
$(".skip").addEventListener("click", (e) => {
  e.preventDefault();
  $("#main").focus();
});
// Cambiar #reporte por #inicio dispara este evento; render sustituye el contenido sin descargar otro HTML completo.
window.addEventListener("hashchange", () => {
  render();
  window.scrollTo(0, 0);
  // Mueve el foco al contenido para facilitar la navegación con teclado sin provocar otro desplazamiento.
  $("#main").focus({ preventScroll: true });
});
// Función asíncrona que se ejecuta inmediatamente al cargar el módulo: recupera preferencias, sesión y catálogos.
(async () => {
  try {
    // parse transforma las preferencias guardadas de texto JSON a una lista; un dato corrupto se ignora con catch.
    const prefs = JSON.parse(localStorage.getItem("cd-accessibility") || "[]");
    for (const p of prefs)
      if (["large", "contrast", "dark"].includes(p))
        document.body.classList.add(p);
  } catch {}
  nav();
  $("#main").innerHTML = home();
  try {
    const auth = await api("/auth");
    state.user = auth.user;
    state.csrf = auth.csrf;
    // Ejecuta las dos consultas independientes en paralelo; el resultado conserva el orden: directorio y contenidos.
    const [d, c] = await Promise.all([api("/directory"), api("/content")]);
    state.directory = d.items;
    state.directoryLoaded = true;
    state.content = c.items;
  } catch (e) {
    $("#connection").textContent = e.message;
  }
  render();
})();
