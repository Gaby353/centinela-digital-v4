import { esc, safeURL, state } from "../core.js";
import { securityLocations, normalizeSearch, mapURL, directionsURL } from "../security-locations.js";

function locations() {
  if (state.directoryLoaded) return state.directory.filter(item => item.address).map(item => ({
    id: String(item.id), name: item.name, municipality: item.region, address: item.address,
    service: item.service, source: item.source_url,
  }));
  return securityLocations;
}
function locationCard(item, selected) {
  return `<article class="card location-card" data-location-card="${esc(item.id)}">
    <span class="eyebrow">${esc(item.municipality)}</span>
    <h3>${esc(item.name)}</h3>
    <address class="institution-address"><b>Dirección:</b> ${esc(item.address)}</address>
    <p>${esc(item.service)}</p>
    <div class="actions">
      <button class="btn secondary small" type="button" data-location="${esc(item.id)}" aria-pressed="${item.id === selected}" aria-controls="security-map">Ver en el mapa</button>
      <a class="btn secondary small" href="${safeURL(directionsURL(item))}" target="_blank" rel="noopener noreferrer">Cómo llegar ↗</a>
    </div>
    <a class="source" href="${safeURL(item.source)}" target="_blank" rel="noopener noreferrer">Fuente de la dirección ↗</a>
  </article>`;
}

function mapPanel(item) {
  return `<div class="card location-map" id="security-map" tabindex="-1">
    <div aria-live="polite"><h3>${esc(item.name)}</h3>
    <address class="institution-address">${esc(item.address)}</address></div>
    <iframe title="Mapa de ${esc(item.name)}" src="${esc(mapURL(item))}" loading="lazy" referrerpolicy="no-referrer" allowfullscreen></iframe>
    <p class="muted">El mapa requiere internet. Si no carga, puedes consultar la dirección escrita o <a href="${safeURL(directionsURL(item))}" target="_blank" rel="noopener noreferrer">abrir Cómo llegar en Google Maps</a>.</p>
  </div>`;
}

export function securityMap() {
  const rows = locations();
  const first = rows[0];
  return `<section class="section" aria-labelledby="security-locations-title">
    <h2 id="security-locations-title">Mapa de instituciones de seguridad y justicia</h2>
    <p>Localiza sedes en Chimalhuacán y otros municipios del Estado de México. Selecciona «Ver en el mapa» para consultar su ubicación.</p>
    <div class="field-grid">
      <label>Buscar institución o dirección<input id="location-search" type="search" placeholder="Ej. policía, Fiscalía, Nezahualcóyotl"></label>
      <label>Municipio<select id="location-municipality"><option value="">Todos los municipios</option>${[...new Set(rows.map((item) => item.municipality))].map((name) => `<option value="${esc(name)}">${esc(name)}</option>`).join("")}</select></label>
    </div>
    <p id="location-count" role="status">${rows.length} sedes disponibles</p>
    <div id="location-map-panel">${first ? mapPanel(first) : ""}</div>
    <div class="type-grid section" id="location-results">${rows.map((item) => locationCard(item, first?.id)).join("")}</div>
    <p class="muted"><small>Selección de sedes; no incluye todas las instituciones del estado. Consulta la fuente de cada dirección. Confirma la atención disponible con la institución antes de acudir.</small></p>
  </section>`;
}

export function bindSecurityMap() {
  const search = document.querySelector("#location-search");
  if (!search) return;
  const municipality = document.querySelector("#location-municipality");
  const results = document.querySelector("#location-results");
  const panel = document.querySelector("#location-map-panel");
  let selected = locations()[0]?.id;
  function update() {
    const q = normalizeSearch(search.value);
    const rows = locations().filter(item => (!municipality.value || item.municipality === municipality.value) && normalizeSearch(`${item.name} ${item.address} ${item.service} ${item.municipality}`).includes(q));
    const current = rows.find((item) => item.id === selected) || rows[0];
    if (current?.id !== selected) {
      selected = current?.id || null;
      panel.innerHTML = current ? mapPanel(current) : "";
    }
    document.querySelector("#location-count").textContent = `${rows.length} ${rows.length === 1 ? "sede disponible" : "sedes disponibles"}`;
    results.innerHTML = rows.length
      ? rows.map((item) => locationCard(item, selected)).join("")
      : '<div class="notice">No se encontraron sedes. Prueba otro nombre o selecciona todos los municipios.</div>';
  }
  search.addEventListener("input", update);
  municipality.addEventListener("change", update);
  results.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-location]");
    if (!button) return;
    const item = locations().find((row) => row.id === button.dataset.location);
    if (!item) return;
    selected = item.id;
    panel.innerHTML = mapPanel(item);
    results.querySelectorAll("button[data-location]").forEach((control) => {
      control.setAttribute("aria-pressed", String(control.dataset.location === selected));
    });
    document.querySelector("#security-map").focus({ preventScroll: true });
    panel.scrollIntoView({ block: "start" });
  });
}
