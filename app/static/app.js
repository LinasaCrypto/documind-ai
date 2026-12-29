import { api, avisar, boton, campo, confirmar, fecha, formulario, h, iniciar, insignia, ir, momento, recargar, vacio, vistaCuentas } from "./base.js";

const lector = ["lector"];
const pasaje = (p) => h("blockquote", {}, h("p", {}, p.texto), h("cite", {}, `${p.documento}, página ${p.pagina}`));

function respuesta(r) {
  const cuerpo = [];
  if (!r.suficiente) cuerpo.push(h("p", { clase: "nota" }, r.pasajes.length ? "Tus documentos no parecen responder esta pregunta." : "Ningún pasaje se parece a tu pregunta. Prueba con palabras que usaría el documento."));
  else if (r.origen === "ia") cuerpo.push(h("ul", { clase: "afirmaciones" }, r.afirmaciones.map((a) => h("li", {}, h("p", {}, a.texto), a.verificada ? h("blockquote", {}, h("p", {}, `«${a.cita}»`), h("cite", {}, `${a.documento}, página ${a.pagina}`)) : insignia("Sin cita comprobable: revísala", "mal")))));
  else cuerpo.push(h("p", { clase: "suave" }, "Pasajes más parecidos. Lee si alguno responde tu pregunta."), r.pasajes.map(pasaje));
  if (r.falta) cuerpo.push(h("p", {}, h("strong", {}, "Falta: "), r.falta));
  if (r.pasajes.length && (r.origen === "ia" || !r.suficiente)) cuerpo.push(h("details", {}, h("summary", {}, `Pasajes consultados (${r.pasajes.length})`), r.pasajes.map(pasaje)));
  return h("article", { clase: "panel" }, h("div", { clase: "fila entre" }, h("h2", {}, r.pregunta), insignia(r.origen === "ia" ? "Redactada por IA" : "Búsqueda sin IA", r.origen === "ia" ? "ojo" : "")), cuerpo, r.fecha && h("small", {}, `${r.documento ?? "Todos los documentos"} · ${momento(r.fecha)}`));
}

async function preguntar(c, id) {
  const { documentos, ia } = await api("/documentos");
  c.append(h("h1", {}, "Preguntar"));
  if (!documentos.length) return c.append(vacio("Sube un PDF para empezar.", h("button", { type: "button", onclick: () => ir("documentos") }, "Ir a mis documentos")));
  const historial = await api("/preguntas");
  const zona = h("div", { clase: "apilado", "aria-live": "polite" }, historial.map(respuesta));
  c.append(h("section", { clase: "panel" }, formulario({
    campos: [{ nombre: "documento_id", etiqueta: "Buscar en", tipo: "select", valor: id, opciones: [["", "Todos mis documentos"], ...documentos.map((d) => [d.id, d.nombre])] }, { nombre: "pregunta", etiqueta: "Pregunta", tipo: "textarea", rows: 2, required: true, minlength: 3, maxlength: 500, placeholder: "¿Cuántos libros me puedo llevar?" }],
    accion: ia ? "Preguntar" : "Buscar pasajes", alEnviar: async (d, f) => { const r = await api("/preguntas", { cuerpo: { ...d, documento_id: d.documento_id ? Number(d.documento_id) : null } }); zona.prepend(respuesta(r)); f.elements.pregunta.value = ""; },
  }), ia && h("p", { clase: "suave" }, "La IA puede equivocarse. Las citas se comparan con el documento, pero lee el pasaje antes de confiar.")),
  historial.length > 0 && h("div", { clase: "titulo" }, h("h2", {}, "Historial"), boton("Borrar historial", async () => { if (await confirmar("Se borrarán todas tus preguntas y respuestas.", "Borrar")) { await api("/preguntas", { metodo: "DELETE" }); recargar(); } })), zona);
}

async function documentos(c) {
  const { documentos: lista, ocr } = await api("/documentos");
  c.append(h("h1", {}, "Mis documentos"), h("div", { clase: "dos der" }, lista.length ? h("div", { clase: "apilado" }, lista.map((d) => h("a", { clase: "panel documento", href: `#/documento/${d.id}` }, h("h2", {}, d.nombre), h("p", { clase: "suave" }, `${d.paginas} páginas · ${fecha(d.creado)}`), h("div", { clase: "fila" }, d.paginas_ocr > 0 && insignia(`${d.paginas_ocr} leídas con OCR`, "ojo"), d.paginas_vacias > 0 && insignia(`${d.paginas_vacias} sin texto`, "mal"))))) : vacio("Todavía no subiste documentos."),
    h("section", { clase: "panel" }, h("h2", {}, "Subir PDF"), formulario({ campos: [{ nombre: "archivo", etiqueta: "Archivo", tipo: "file", accept: "application/pdf", required: true, ayuda: `Hasta 15 MB y 300 páginas. ${ocr ? "Las páginas escaneadas se leen con OCR." : "El OCR no está instalado: los escaneos no se leerán."}` }], accion: "Subir",
      alEnviar: async (d) => { const f = new FormData(); f.append("archivo", d.archivo); const r = await api("/documentos", { archivo: f }); avisar("Documento listo."); ir(`documento/${r.id}`); } }), h("p", { clase: "suave" }, "Solo tú ves tus documentos."))));
}

async function documento(c, id) {
  const d = await api(`/documentos/${id}`);
  const r = d.resumen;
  c.append(h("div", { clase: "titulo" }, h("div", {}, h("a", { href: "#/documentos" }, "Mis documentos"), h("h1", {}, d.nombre), h("p", { clase: "suave" }, `${d.paginas} páginas`)), h("button", { type: "button", onclick: () => ir(`preguntar/${id}`) }, "Preguntar sobre este")),
    d.paginas_ocr > 0 && h("p", { clase: "nota" }, `${d.paginas_ocr} páginas se leyeron con OCR y pueden tener errores.`), d.paginas_vacias > 0 && h("p", { clase: "nota" }, `${d.paginas_vacias} páginas no tienen texto y no aparecerán en las búsquedas.`),
    h("section", { clase: "panel" }, h("div", { clase: "fila entre" }, h("h2", {}, r?.origen === "extracto" ? "Frases destacadas" : "Resumen"), r && insignia(r.origen === "ia" ? "Redactado por IA" : "Extraídas del texto, sin IA", r.origen === "ia" ? "ojo" : "")),
      r ? [h("ul", { clase: "afirmaciones" }, r.puntos.map((p) => h("li", {}, p.texto, h("small", {}, ` Página ${p.pagina}`)))), r.leidas < d.paginas && h("p", { clase: "nota" }, `El documento es largo: el resumen cubre hasta la página ${r.leidas}.`)] : h("p", { clase: "suave" }, "Todavía no hay resumen."),
      boton(r ? "Volver a generar" : "Generar resumen", () => api(`/documentos/${id}/resumen`, { metodo: "POST" }).then(recargar))),
    h("div", { clase: "acciones" }, h("a", { href: `/api/documentos/${id}/archivo`, download: "" }, "Descargar PDF"), boton("Borrar documento", async () => { if (await confirmar("Se borrarán el PDF, sus preguntas y las respuestas dadas sobre toda tu biblioteca, porque podrían citarlo.", "Borrar")) { await api(`/documentos/${id}`, { metodo: "DELETE" }); ir("documentos"); } }, { clase: "peligro" })));
}

iniciar({
  preguntar: { titulo: "Preguntar", roles: lector, mostrar: preguntar },
  documentos: { titulo: "Documentos", roles: lector, mostrar: documentos },
  documento: { titulo: "Documento", roles: lector, oculta: true, padre: "documentos", mostrar: documento },
  cuentas: { ...vistaCuentas, roles: ["admin"] },
}, "preguntar");
