// Piezas de interfaz compartidas por todas las vistas. Sin dependencias externas.

export const estado = { usuario: null, info: {} };

/** Permite escribir `condicion && elemento` sin que aparezca «false» en pantalla. */
const visibles = (hijos) => hijos.flat(Infinity).filter((x) => x !== null && x !== undefined && x !== false);

/** Crea un elemento. El texto se inserta como texto, nunca como HTML. */
export function h(etiqueta, props = {}, ...hijos) {
  const el = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(props)) {
    if (valor === null || valor === undefined || valor === false) continue;
    if (clave.startsWith("on")) el.addEventListener(clave.slice(2), valor);
    else if (clave === "clase") el.className = valor;
    else if (clave === "estilo") Object.entries(valor).forEach(([p, v]) => el.style.setProperty(p, v));
    else if (["value", "checked", "disabled", "selected"].includes(clave)) el[clave] = valor;
    else el.setAttribute(clave, valor === true ? "" : valor);
  }
  el.append(...visibles(hijos));
  return el;
}

export async function api(ruta, { metodo, cuerpo, archivo } = {}) {
  const opciones = { method: metodo ?? (cuerpo || archivo ? "POST" : "GET"), headers: {} };
  if (cuerpo) {
    opciones.headers["Content-Type"] = "application/json";
    opciones.body = JSON.stringify(cuerpo);
  } else if (archivo) opciones.body = archivo;
  let respuesta;
  try {
    respuesta = await fetch(`/api${ruta}`, opciones);
  } catch {
    throw new Error("No hay conexión con el servidor.");
  }
  const datos = respuesta.status === 204 ? null : await respuesta.json().catch(() => null);
  if (respuesta.status === 401 && estado.usuario) location.reload();
  if (!respuesta.ok) throw new Error(datos?.detail ?? "No se pudo completar la acción.");
  return datos;
}

export function avisar(texto, tipo = "bien") {
  const caja = document.getElementById("avisos");
  const aviso = h("p", { clase: `aviso-flotante ${tipo}` }, texto);
  caja.append(aviso);
  setTimeout(() => aviso.remove(), tipo === "mal" ? 7000 : 4000);
}

/** Ejecuta una acción con el botón bloqueado y muestra el error si falla. */
export async function hacer(boton, accion, exito) {
  boton.disabled = true;
  try {
    const resultado = await accion();
    if (exito) avisar(exito);
    return resultado ?? true;
  } catch (error) {
    avisar(error.message, "mal");
    return false;
  } finally {
    boton.disabled = false;
  }
}

export function boton(texto, accion, { clase = "secundario", exito, ...props } = {}) {
  return h("button", {
    type: "button", clase, ...props,
    onclick: (e) => hacer(e.currentTarget, () => accion(e), exito),
  }, texto);
}

export function dialogo(titulo, ...contenido) {
  const caja = h("dialog", { "aria-label": titulo },
    h("header", {}, h("h2", {}, titulo),
      h("button", { type: "button", clase: "cerrar", "aria-label": "Cerrar", onclick: () => caja.close() }, "×")),
    contenido);
  caja.addEventListener("close", () => caja.remove());
  document.body.append(caja);
  caja.showModal();
  return caja;
}

export function confirmar(texto, accion = "Sí, continuar") {
  return new Promise((listo) => {
    let respuesta = false;
    const caja = dialogo("Confirma la acción", h("p", {}, texto), h("div", { clase: "acciones" },
      h("button", { type: "button", clase: "peligro", onclick: () => { respuesta = true; caja.close(); } }, accion),
      h("button", { type: "button", clase: "secundario", onclick: () => caja.close() }, "Cancelar")));
    caja.addEventListener("close", () => listo(respuesta));
  });
}

let contador = 0;
export function campo({ nombre, etiqueta, tipo = "text", opciones, ayuda, ancho, valor, ...props }) {
  const id = `c${++contador}`;
  const comunes = { id, name: nombre, "aria-describedby": ayuda ? `${id}-a` : null, ...props };
  let control;
  if (tipo === "select") {
    control = h("select", comunes, opciones.map(([v, t]) => h("option", { value: v, selected: String(v) === String(valor) }, t)));
  } else if (tipo === "textarea") control = h("textarea", { rows: 4, ...comunes, value: valor ?? "" });
  else if (tipo === "checkbox") {
    return h("div", { clase: "campo casilla" }, h("input", { ...comunes, type: tipo, checked: Boolean(valor) }),
      h("label", { for: id }, etiqueta), ayuda && h("small", { id: `${id}-a` }, ayuda));
  } else control = h("input", { ...comunes, type: tipo, ...(tipo === "file" ? {} : { value: valor ?? "" }) });
  return h("div", { clase: `campo ${ancho ?? ""}` }, h("label", { for: id }, etiqueta), control,
    ayuda && h("small", { id: `${id}-a` }, ayuda));
}

/** Formulario completo. `alEnviar` recibe un objeto con los valores ya convertidos. */
export function formulario({ campos, accion = "Guardar", alEnviar, exito, clase = "" }) {
  const error = h("p", { clase: "error", role: "alert" });
  const enviar = h("button", { type: "submit" }, accion);
  const f = h("form", { clase: `formulario ${clase}` }, campos.map((c) => (c instanceof Node ? c : campo(c))),
    error, h("div", { clase: "acciones" }, enviar));
  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    error.textContent = "";
    enviar.disabled = true;
    try {
      await alEnviar(leer(f), f);
      if (exito) avisar(exito);
    } catch (fallo) {
      error.textContent = fallo.message;
    } finally {
      enviar.disabled = false;
    }
  });
  return f;
}

export function leer(f) {
  const datos = {};
  for (const c of f.elements) {
    if (!c.name) continue;
    if (c.type === "checkbox") datos[c.name] = c.checked;
    else if (c.type === "file") datos[c.name] = c.files[0] ?? null;
    else if (c.type === "number") datos[c.name] = c.value === "" ? null : Number(c.value);
    else datos[c.name] = c.value.trim() === "" ? null : c.value;
  }
  return datos;
}

export function vacio(texto, ...acciones) {
  return h("div", { clase: "vacio" }, h("p", {}, texto), acciones);
}

/** columnas: [[título, fila => contenido, clase?]] */
export function tabla(columnas, filas, textoVacio = "Todavía no hay datos.") {
  if (!filas.length) return vacio(textoVacio);
  return h("div", { clase: "tabla", tabindex: 0, role: "region", "aria-label": "Tabla de datos" }, h("table", {},
    h("thead", {}, h("tr", {}, columnas.map(([t, , c]) => h("th", { scope: "col", clase: c }, t)))),
    h("tbody", {}, filas.map((f) => h("tr", {}, columnas.map(([, ver, c]) => h("td", { clase: c }, ver(f))))))));
}

export function insignia(texto, tono = "") {
  return h("span", { clase: `insignia ${tono}` }, texto);
}

export function cifra(titulo, valor, nota) {
  return h("div", { clase: "cifra" }, h("span", {}, titulo), h("strong", {}, String(valor)), nota && h("small", {}, nota));
}

/** Barras horizontales de una sola serie, con el valor escrito. datos: [[nombre, número, texto?]] */
export function barras(datos, titulo) {
  const mayor = Math.max(...datos.map((d) => d[1]), 0) || 1;
  if (!datos.length) return vacio("No hay datos para el gráfico.");
  return h("ul", { clase: "barras", "aria-label": titulo }, datos.map(([nombre, n, texto]) =>
    h("li", { title: `${nombre}: ${texto ?? n}` }, h("span", { clase: "nombre" }, nombre),
      h("span", { clase: "pista", "aria-hidden": "true" }, h("i", { estilo: { width: `${Math.max(0, (n / mayor) * 100)}%` } })),
      h("span", { clase: "valor" }, texto ?? String(n)))));
}

/** Columnas verticales para series de tiempo. Escribe la primera, la última y la mayor. */
export function columnas(datos, titulo, formato = String) {
  if (!datos.length) return vacio("No hay datos para el gráfico.");
  const mayor = Math.max(...datos.map((d) => d[1]), 0) || 1;
  const pico = datos.findIndex((d) => d[1] === mayor);
  return h("figure", { clase: "columnas-grafico" }, h("figcaption", {}, titulo),
    h("ol", {}, datos.map(([nombre, n], i) => h("li", { title: `${nombre}: ${formato(n)}`, tabindex: 0, "aria-label": `${nombre}: ${formato(n)}` },
      h("span", { clase: "dato" }, i === pico ? formato(n) : ""),
      h("i", { estilo: { height: `${Math.max(n > 0 ? 2 : 0, (n / mayor) * 100)}px` } }),
      h("span", { clase: "eje" }, i === 0 || i === datos.length - 1 || datos.length <= 8 ? nombre : "")))));
}

const fechas = (opciones) => (valor) => {
  if (!valor) return "—";
  // Una fecha sin hora no pertenece a ninguna zona: se muestra tal cual.
  const suelta = valor.length === 10;
  return new Intl.DateTimeFormat("es-PE", { ...opciones, timeZone: suelta ? "UTC" : estado.info.zona })
    .format(new Date(suelta ? `${valor}T00:00:00Z` : valor));
};
export const fecha = fechas({ day: "numeric", month: "short", year: "numeric" });
export const hora = fechas({ hour: "2-digit", minute: "2-digit" });
export const momento = fechas({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
/** Los importes viajan en céntimos enteros para no perder precisión. */
export const dinero = (centimos, moneda = "PEN") =>
  new Intl.NumberFormat("es-PE", { style: "currency", currency: moneda }).format(centimos / 100);

// ---------- Navegación y acceso ----------

let vistas = {};
let vistaInicial = "";
let turno = 0;
let sondeo = null;

export const ir = (ruta) => {
  if (location.hash === `#/${ruta}`) return pintar();
  location.hash = `#/${ruta}`;
};
export const recargar = () => pintar(true);

const permitida = (v) => (v.publica || estado.usuario) && (!v.roles || v.roles.includes(estado.usuario?.rol));

async function pintar(mismaVista = false) {
  const mio = ++turno;
  sondeo = null;
  const [clave, ...resto] = location.hash.replace(/^#\//, "").split("/");
  let nombre = clave in vistas && permitida(vistas[clave]) ? clave : null;
  if (!nombre && clave === "entrar") return pantallaAcceso();
  if (!nombre) nombre = [vistaInicial, ...Object.keys(vistas)].flat().find((v) => vistas[v] && !vistas[v].oculta && permitida(vistas[v]));
  if (!nombre) return pantallaAcceso();
  if (!document.getElementById("contenido")) armazon();
  const vista = vistas[nombre];
  const contenido = document.getElementById("contenido");
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.dataset.vista === (vista.padre ?? nombre)) {
      a.setAttribute("aria-current", "page");
      a.parentElement.scrollLeft = a.offsetLeft - 40;
    } else a.removeAttribute("aria-current");
  });
  document.title = `${vista.titulo} · ${estado.info.nombre}`;
  if (!mismaVista) contenido.replaceChildren(h("p", { clase: "cargando" }, "Cargando…"));
  const lienzo = h("div", { clase: `vista vista-${nombre}` });
  lienzo.append = (...hijos) => Element.prototype.append.apply(lienzo, visibles(hijos));
  try {
    const partes = resto.map(decodeURIComponent);
    const datos = await vista.mostrar(lienzo, ...partes);
    if (vista.leer && mio === turno) sondeo = { leer: () => vista.leer(...partes), visto: JSON.stringify(datos) };
  } catch (error) {
    lienzo.replaceChildren(h("div", { clase: "vacio" }, h("p", { clase: "error", role: "alert" }, error.message), boton("Reintentar", () => pintar())));
  }
  if (mio === turno) contenido.replaceChildren(lienzo);
}

const ocupada = () => document.hidden || document.querySelector("dialog[open]")
  || document.activeElement?.closest("#contenido input, #contenido textarea, #contenido select")
  || [...document.querySelectorAll("#contenido textarea, #contenido .redactar input")].some((x) => x.value);

/** Vuelve a pintar una vista con `leer` solo si sus datos cambiaron y nadie está escribiendo. */
async function sondear() {
  const actual = sondeo;
  if (!actual || ocupada()) return;
  try {
    const nuevo = JSON.stringify(await actual.leer());
    if (nuevo !== actual.visto && actual === sondeo && !ocupada()) await pintar(true);
  } catch { /* Sin conexión por un momento: se intenta de nuevo en la próxima vuelta. */ }
}

function armazon() {
  const { info, usuario } = estado;
  const enlaces = Object.entries(vistas).filter(([, v]) => !v.oculta && permitida(v))
    .map(([clave, v]) => h("a", { href: `#/${clave}`, "data-vista": clave }, v.titulo));
  document.getElementById("app").replaceChildren(
    h("header", { clase: "barra" }, h("a", { clase: "marca", href: "#/" }, h("img", { src: "/static/icono.svg", alt: "", width: 28, height: 28 }), info.nombre),
      h("nav", { "aria-label": "Principal" }, enlaces),
      h("div", { clase: "cuenta" }, usuario ? [
        h("button", { type: "button", clase: "enlace", onclick: verCuenta }, usuario.nombre),
        boton("Salir", async () => { await api("/salir", { metodo: "POST" }); location.hash = ""; location.reload(); })]
        : h("a", { href: "#/entrar" }, "Entrar"))),
    ...info.avisos.map((a) => h("p", { clase: "aviso" }, a)),
    h("main", { id: "contenido", tabindex: -1 }));
}

function verCuenta() {
  const { usuario, info } = estado;
  const caja = dialogo("Tu cuenta", h("p", {}, `${usuario.nombre} · ${usuario.correo}`), h("p", { clase: "suave" }, info.roles[usuario.rol]),
    h("details", {}, h("summary", {}, "Cambiar mi contraseña"),
      formulario({
        campos: [{ nombre: "actual", etiqueta: "Contraseña actual", tipo: "password", required: true, autocomplete: "current-password" },
          { nombre: "nueva", etiqueta: "Contraseña nueva", tipo: "password", required: true, minlength: 8, autocomplete: "new-password", ayuda: "Mínimo 8 caracteres. Se cerrará la sesión en tus otros equipos." }],
        accion: "Cambiar contraseña", exito: "Contraseña cambiada.",
        alEnviar: async (cuerpo) => { await api("/cuenta/clave", { cuerpo }); caja.close(); },
      })),
    info.registro && usuario.rol !== info.rol_admin && h("details", {}, h("summary", {}, "Eliminar mi cuenta y mis datos"),
      formulario({
        campos: [{ nombre: "clave", etiqueta: "Escribe tu contraseña", tipo: "password", required: true, autocomplete: "current-password" }],
        accion: "Eliminar para siempre",
        alEnviar: async (cuerpo) => { await api("/cuenta/eliminar", { cuerpo }); caja.close(); location.hash = ""; location.reload(); },
      })));
}

function pantallaAcceso(registrando = false) {
  const { info } = estado;
  document.title = `Entrar · ${info.nombre}`;
  const datos = [
    registrando && { nombre: "nombre", etiqueta: "Nombre", required: true, autocomplete: "name" },
    { nombre: "correo", etiqueta: "Correo", tipo: "email", required: true, autocomplete: "email" },
    { nombre: "clave", etiqueta: "Contraseña", tipo: "password", required: true, minlength: registrando ? 8 : null, autocomplete: registrando ? "new-password" : "current-password", ayuda: registrando ? "Mínimo 8 caracteres." : null },
  ].filter(Boolean);
  const entrar = async (cuerpo, ruta = "/entrar") => {
    estado.usuario = await api(ruta, { cuerpo });
    document.getElementById("app").replaceChildren();
    if (location.hash === "#/entrar") history.replaceState(null, "", "#/");
    await pintar();
  };
  document.getElementById("app").replaceChildren(h("main", { clase: "acceso", id: "contenido-acceso" },
    h("img", { src: "/static/icono.svg", alt: "", width: 48, height: 48 }), h("h1", {}, info.nombre), h("p", { clase: "suave" }, info.lema),
    formulario({ campos: datos, accion: registrando ? "Crear cuenta" : "Entrar", alEnviar: (d) => entrar(d, registrando ? "/registro" : "/entrar") }),
    info.registro && h("button", { type: "button", clase: "enlace", onclick: () => pantallaAcceso(!registrando) }, registrando ? "Ya tengo cuenta" : "Crear una cuenta"),
    Object.values(vistas).some((v) => v.publica) && h("a", { href: "#/" }, "Volver a la página pública"),
    info.cuentas_demo.length > 0 && !registrando && h("section", { clase: "demo" }, h("h2", {}, "Cuentas de demostración"),
      h("p", { clase: "suave" }, "Los datos son ficticios."),
      info.cuentas_demo.map((c) => boton(`Entrar como ${c.rol}`, () => entrar({ correo: c.correo, clave: c.clave }))))));
}

/** Vista de administración de cuentas, lista para usarse en cualquier proyecto con roles. */
export const vistaCuentas = {
  titulo: "Cuentas",
  async mostrar(c) {
    const { roles } = estado.info;
    const lista = await api("/usuarios");
    const nuevaClave = (u) => {
      const caja = dialogo(`Nueva contraseña para ${u.nombre}`, formulario({
        campos: [{ nombre: "clave", etiqueta: "Contraseña nueva", tipo: "password", required: true, minlength: 8, autocomplete: "new-password", ayuda: "Entrégasela en persona y pídele que la cambie al entrar." }],
        alEnviar: async (cuerpo) => { await api(`/usuarios/${u.id}/clave`, { metodo: "PUT", cuerpo }); caja.close(); recargar(); }, exito: "Contraseña cambiada.",
      }));
    };
    const cambiar = (u, cuerpo) => api(`/usuarios/${u.id}`, { metodo: "PATCH", cuerpo }).then(recargar);
    c.append(h("div", { clase: "titulo" }, h("h1", {}, "Cuentas"), h("button", { type: "button", onclick: () => {
      const caja = dialogo("Nueva cuenta", formulario({
        campos: [{ nombre: "nombre", etiqueta: "Nombre", required: true }, { nombre: "correo", etiqueta: "Correo", tipo: "email", required: true },
          { nombre: "clave", etiqueta: "Contraseña inicial", tipo: "password", required: true, minlength: 8, autocomplete: "new-password" },
          { nombre: "rol", etiqueta: "Rol", tipo: "select", opciones: Object.entries(roles) }],
        alEnviar: async (cuerpo) => { await api("/usuarios", { cuerpo }); caja.close(); recargar(); }, exito: "Cuenta creada.",
      }));
    } }, "Nueva cuenta")),
    tabla([["Nombre", (u) => u.nombre], ["Correo", (u) => u.correo], ["Rol", (u) => roles[u.rol]],
      ["Estado", (u) => insignia(u.activo ? "Activa" : "Desactivada", u.activo ? "bien" : "")],
      ["", (u) => u.id !== estado.usuario.id && h("div", { clase: "acciones" },
        !estado.info.registro && h("button", { type: "button", clase: "secundario", onclick: () => nuevaClave(u) }, "Nueva contraseña"),
        boton(u.activo ? "Desactivar" : "Activar", () => cambiar(u, { activo: !u.activo })))]], lista));
    const registro = await api("/auditoria");
    c.append(h("h2", {}, "Registro de actividad"), tabla([["Fecha", (a) => momento(a.fecha)], ["Quién", (a) => a.usuario],
      ["Acción", (a) => a.accion.replaceAll("_", " ")], ["Detalle", (a) => a.detalle]], registro));
  },
};

export async function iniciar(definicion, inicial) {
  vistas = definicion;
  vistaInicial = inicial;
  try {
    estado.info = await api("/sesion");
    estado.usuario = estado.info.usuario;
  } catch (error) {
    document.getElementById("app").replaceChildren(vacio(error.message, boton("Reintentar", () => location.reload())));
    return;
  }
  addEventListener("hashchange", () => pintar());
  setInterval(sondear, 8000);
  // Red de seguridad: ningún fallo queda en silencio.
  addEventListener("unhandledrejection", (e) => avisar(e.reason?.message ?? "Algo falló.", "mal"));
  await pintar();
}
