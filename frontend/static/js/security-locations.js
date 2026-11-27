// Sedes públicas consultadas el 24/11/2026. No son un inventario exhaustivo.
// Las direcciones se conservan localmente; Google Maps resuelve su ubicación.
const agenciesSource = "https://www.fiscaliaedomex.gob.mx/odisea-y-alerta-amber/directorio-de-agencias/";
export const securityLocations = [
  {
    id: "policia-chimalhuacan",
    name: "Seguridad Ciudadana y Tránsito Municipal de Chimalhuacán",
    municipality: "Chimalhuacán",
    address: "Calle Oyamel, manzana 062, Tlatel Xochitenco, C.P. 56366, Chimalhuacán, Estado de México.",
    service: "Policía municipal y seguridad ciudadana.",
    source: "https://alertadegenero.edomex.gob.mx/sites/alertadegenero.edomex.gob.mx/files/files/CHIMALHUACAN_opt.pdf",
  },
  {
    id: "fiscalia-chimalhuacan",
    name: "Ministerio Público especializado de Chimalhuacán",
    municipality: "Chimalhuacán",
    address: "Av. Nezahualcóyotl 4, Santa María Nativitas, C.P. 56330, Chimalhuacán, Estado de México.",
    service: "Agencia especializada en violencia familiar, sexual y de género (FGJEM).",
    source: agenciesSource,
  },
  {
    id: "seguridad-estatal",
    name: "Secretaría de Seguridad del Estado de México",
    municipality: "Toluca",
    address: "Boulevard Miguel Alemán Valdés No. 175, San Pedro Totoltepec, Toluca, Estado de México.",
    service: "Sede de la Secretaría de Seguridad estatal.",
    source: "https://sseguridad.edomex.gob.mx/contacta",
  },
  {
    id: "fiscalia-toluca",
    name: "Fiscalía General de Justicia del Estado de México",
    municipality: "Toluca",
    address: "José María Morelos Oriente 1300, colonia San Sebastián, Toluca, Estado de México.",
    service: "Sede de la Fiscalía General de Justicia estatal.",
    source: "https://www.fiscaliaedomex.gob.mx/acerca-de-la-fgjem/contacto/",
  },
  {
    id: "fiscalia-texcoco",
    name: "Ministerio Público especializado de Texcoco",
    municipality: "Texcoco",
    address: "Calle Tenería, manzana 011, La Conchita, C.P. 56170, Texcoco, Estado de México.",
    service: "Agencia especializada en violencia familiar, sexual y de género (FGJEM).",
    source: agenciesSource,
  },
  {
    id: "justicia-ecatepec",
    name: "Centro de Justicia para las Mujeres de Ecatepec",
    municipality: "Ecatepec de Morelos",
    address: "Calle Noche Buena, colonia Chula Vista, C.P. 55030, Ecatepec de Morelos, Estado de México.",
    service: "Atención especializada de la Fiscalía para mujeres.",
    source: agenciesSource,
  },
];

export function normalizeSearch(value) {
  return String(value).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("es").trim();
}

export function filterLocations(query = "", municipality = "") {
  const q = normalizeSearch(query);
  return securityLocations.filter((item) =>
    (!municipality || item.municipality === municipality) &&
    normalizeSearch(`${item.name} ${item.municipality} ${item.address} ${item.service}`).includes(q),
  );
}

export function locationQuery(item) {
  return `${item.name}, ${item.address}`;
}

export function mapURL(item) {
  return `https://www.google.com/maps?q=${encodeURIComponent(locationQuery(item))}&output=embed&hl=es`;
}

export function directionsURL(item) {
  return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(locationQuery(item))}`;
}

export function directoryAddress(item) {
  if (item.address) return item.address;
  if (normalizeSearch(item.name).startsWith("policia de chimalhuacan")) return securityLocations[0].address;
  if (["911", "089", "8001084053"].includes(String(item.phone).replace(/\D/g, ""))) {
    return "Atención telefónica; esta línea no tiene una sede de atención presencial en el directorio.";
  }
  return "Dirección presencial pendiente de confirmar.";
}
