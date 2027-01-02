"use client";

/**
 * Idiomas de la interfaz (i18n ligero, sin librerías externas).
 *
 * - Español es el idioma por defecto y la fuente de verdad: las claves nuevas
 *   se agregan primero al diccionario `es` y TypeScript exige su versión en
 *   los demás idiomas (Record<ClaveTexto, string>).
 * - La elección persiste en localStorage ("dinamyt_lang") y aplica al
 *   instante en toda la app vía Context (sin recargar).
 * - Para agregar un idioma: añadirlo a IDIOMAS y crear su diccionario.
 * - Componentes: const { t, idioma, setIdioma } = useI18n(); ... t("menu.inicio")
 */

import { createContext, useContext, useEffect, useState } from "react";

export type Idioma = "es" | "en";

export const IDIOMAS: { codigo: Idioma; etiqueta: string }[] = [
  { codigo: "es", etiqueta: "Español" },
  { codigo: "en", etiqueta: "English" },
];

const STORAGE_KEY = "dinamyt_lang";

/**
 * ── LA COOKIE DEL IDIOMA, que cruza las cuatro webs ──────────────────────────
 *
 * El mismo problema que el tema, y la misma solucion: `localStorage` es POR
 * ORIGEN y las apps viven en subdominios distintos, asi que elegir ingles aqui
 * no se notaba en las otras tres. La copia en `users.locale` solo llega cuando
 * hay sesion y cuando contesta el servidor.
 *
 * Una cookie en el dominio padre (`.dinamyt.org`) la leen las cuatro, y viaja
 * en el acto. Ver el bloque equivalente en el modulo del tema.
 */
const COOKIE_IDIOMA = 'dinamyt_idioma';

function dominioDeLaCookie(): string {
  if (typeof location === 'undefined') return '';
  const host = location.hostname;
  if (host === 'localhost' || /^[\d.]+$/.test(host)) return '';
  const partes = host.split('.');
  // ⚠️ `>= 2` y no `> 2`. Aquí estaba el fallo de «el tema y el idioma no se
  // sincronizan»: el portal vive en `dinamyt.org` —DOS etiquetas—, así que era
  // la única de las cuatro webs que escribía esta cookie SIN dominio, y una
  // cookie sin dominio es de ese host y de nadie más. Elegir el modo claro o el
  // inglés EN EL PORTAL —que es justo donde está Configuración, o sea donde se
  // elige de verdad— no llegaba a Membresías ni a Campeonatos. Al revés sí
  // funcionaba, porque los subdominios tienen tres etiquetas: de ahí el «unas
  // veces cruza y otras no».
  return partes.length >= 2 ? `; domain=.${partes.slice(-2).join('.')}` : '';
}

/** Lo que eligio esta persona en CUALQUIERA de las cuatro webs, o `null`. */
/**
 * La firma de la cookie: `en~<id>`. Es el mismo mecanismo que el del tema, y
 * está por lo mismo — la cookie es del NAVEGADOR y no de la cuenta, así que sin
 * firma quien salía de una cuenta y entraba en otra se encontraba el idioma de
 * la anterior. Ver el bloque «DE QUIÉN ES LA ELECCIÓN» en el módulo del tema.
 */
const ANON = 'anon';

/** Quién está dentro AHORA. Lo fija `AplicarApariencia` al montar. */
let cuentaActual: string | null = null;

export function fijarCuentaIdioma(id: string | null): void {
  cuentaActual = id || null;
}

function brutoIdioma(): string | null {
  if (typeof document === 'undefined') return null;
  const m = new RegExp(`(?:^|; )${COOKIE_IDIOMA}=([^;]*)`).exec(document.cookie);
  return m ? decodeURIComponent(m[1]) : null;
}

function partesIdioma(bruto: string | null): { valor: string; de: string } {
  if (!bruto) return { valor: '', de: '' };
  const i = bruto.indexOf('~');
  return i === -1
    ? { valor: bruto, de: ANON }
    : { valor: bruto.slice(0, i), de: bruto.slice(i + 1) || ANON };
}

export function idiomaDeLaCookie(): Idioma | null {
  // Sin la firma: para PINTAR da igual de quién sea.
  const { valor } = partesIdioma(brutoIdioma());
  return valor === 'es' || valor === 'en' ? valor : null;
}

/**
 * Borra el idioma guardado EN ESTE NAVEGADOR. La usa la salida de sesión, por
 * lo mismo que su gemela del tema: la siguiente persona que entre aquí no debe
 * heredar el idioma de la anterior. `users.locale` no se toca.
 */
export function olvidarIdiomaDeEsteNavegador(): void {
  if (typeof document === 'undefined') return;
  const dominio = dominioDeLaCookie();
  if (dominio) document.cookie = `${COOKIE_IDIOMA}=; path=/; max-age=0`;
  document.cookie = `${COOKIE_IDIOMA}=; path=/; max-age=0${dominio}`;
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* modo incógnito: no había copia que borrar */
  }
}

function guardarIdiomaEnCookie(i: Idioma) {
  if (typeof document === 'undefined') return;
  const dominio = dominioDeLaCookie();
  // Y antes de escribir, se borra la copia SIN dominio que dejó la versión
  // anterior en `dinamyt.org`. Si no, quedan DOS cookies con este nombre —la
  // de host y la de dominio— y `document.cookie` devuelve las dos: el portal
  // seguiría leyendo la vieja para siempre, que es el fallo de arriba con otro
  // disfraz. Borrar sin dominio solo afecta a la de host: la identidad de una
  // cookie es (nombre, dominio, ruta).
  if (dominio) document.cookie = `${COOKIE_IDIOMA}=; path=/; max-age=0`;
  // Firmada con quien está dentro, como la del tema.
  document.cookie = `${COOKIE_IDIOMA}=${i}~${cuentaActual ?? ANON}; path=/; max-age=31536000; samesite=lax${dominio}`;
}

/**
 * `true` si esta persona ya eligio idioma EN ESTE navegador.
 *
 * Lo mira `AplicarApariencia` antes de imponer el de la cuenta: sin esto, la
 * respuesta del servidor —que puede ser mas vieja que el clic que se acaba de
 * dar— revertia la eleccion. En Campeonatos eso se veia clavado: se elegia
 * ingles y la pantalla volvia a espaniol sola, porque el idioma ni siquiera se
 * estaba guardando en la cuenta y el servidor contestaba `es-CO` cada vez.
 */
export function hayIdiomaElegido(): boolean {
  const { valor, de } = partesIdioma(brutoIdioma());
  if (valor !== 'es' && valor !== 'en') return false;
  // De OTRA cuenta no cuenta: que exista una elección en este navegador no
  // significa que sea de quien está dentro ahora.
  return de === ANON || !cuentaActual || de === cuentaActual;
}

// ─── Diccionario base (español) ──────────────────────────────────────────────
const es = {
  // Menú global
  "menu.etiqueta": "Menú",
  /** Rótulo del bloque de enlaces del panel, y `aria-label` de la barra. */
  "menu.navegacion": "Ir a",
  /** Antetitulo de las pantallas de panel. Dice EN QUE app estas. */
  "app.antetitulo": "DINAMYT · Campeonatos",
  /** El nombre de la APP, que va detras de DINAMYT en la barra (`.marca`). */
  "app.nombreCorto": "Campeonatos",
  "menu.abrir": "Abrir menú",
  "menu.cerrar": "Cerrar menú",
  /* Sin emojis: los del menu eran cuatro y ninguno decia nada que la palabra
     de al lado no dijera ya. Membresias no los lleva, y se lee mas limpio. */
  "menu.inicio": "Inicio",
  "menu.pantallaPublica": "Pantalla pública",
  "menu.modoClaro": "Modo claro",
  "menu.modoOscuro": "Modo oscuro",
  "menu.idioma": "Idioma",
  "menu.sesion": "Sesión",
  "menu.ecosistema": "Ir a DINAMYT",
  "menu.ecosistemaTitulo": "Tu cuenta, tu club y todas tus aplicaciones",
  "pub.controles": "Tema e idioma",
  "rol.admin": "Administrador",
  "rol.superadmin": "Superadmin",
  "rol.juez": "Juez",

  // Cerrar sesión
  /* «Salir», igual que en Membresias y en Academy. Decia «Cerrar sesion»
     aqui y «Salir» alli: la misma accion con dos nombres. */
  "logout.boton": "Salir",
  "logout.cerrando": "Cerrando...",

  // Login
  // ════════════════════════════════════════════════════════════════════════
  //  COMO SE ESCRIBE EN ESTA APP
  // ════════════════════════════════════════════════════════════════════════
  //
  // ── Frase capital, no Title Case ────────────────────────────────────────
  //
  // «Crear campeonato», no «Crear Campeonato». Mayuscula en la primera palabra
  // y en los nombres propios; el resto en minusculas. Es como se escribe en
  // español —el Title Case es una convencion del ingles— y es lo que hace
  // Membresias en toda su interfaz.
  //
  // Se auditó el 5 de septiembre de 2026 y salieron sesenta y nueve textos en
  // Title Case: «Pantalla Publica», «Correo Electronico», «Iniciar Sesion»,
  // «Panel de Administracion», «Nuevo Campeonato», «Criterios de Puntuación»…
  // Puestas al lado de Membresias, las dos apps no parecian escritas por la
  // misma gente, y esa es la mitad de la sensacion de «esto viene de otro
  // sitio». La otra mitad eran las tildes que faltaban en esas mismas
  // palabras.
  //
  // ── Lo que SI va con mayuscula ──────────────────────────────────────────
  //
  //   · Los nombres propios: DINAMYT, Hapkido, Excel, Nequi.
  //   · Los nombres de rol y de esquina de la competencia: «Juez Central»,
  //     «Hong», «Chung», «Knock Down». Son el vocabulario del deporte, no
  //     decoracion, y se leen igual en la planilla de papel.
  //
  // ── Y el tatami es OTRO registro ────────────────────────────────────────
  //
  // Todo lo de `tat.*` y las alertas a pantalla completa (`alert.*`) va en
  // MAYUSCULAS a proposito: se proyecta en una pared y se lee a diez metros,
  // de pie, con ruido. Ahi las mayusculas son legibilidad y no enfasis, y por
  // eso no se tocaron. Lo que se corrigio de `tat.*` son los textos de la
  // MESA —los formularios y los botones del Juez Central—, que se miran de
  // cerca en una tablet como cualquier otro formulario.
  //
  // La regla visual que acompaña a esta (que va en `.display`, en `.eyebrow`
  // y en `.microetiqueta`, y que todo lo demas va en minusculas) vive en
  // `app/estilos-ecosistema.css`, junto a `.microetiqueta`.
  // La cabecera de la tarjeta de entrar: antetitulo en mono, y el titulo con
  // la segunda palabra en oro. Las mismas cuatro claves —y el mismo reparto—
  // que Membresias, Academy y el portal.
  "login.eyebrow": "DINAMYT",
  "login.titulo": "Entrar a",
  "login.tituloAcento": "Campeonatos",
  "login.subtitulo": "Accede con tu cuenta para puntuar o administrar el campeonato.",
  "login.volverAlPortal": "Ir al portal DINAMYT",
  // La espera del salto desde DINAMYT. Dice DE DÓNDE se viene, no solo que se
  // está cargando: quien pulsó «Entrar a Campeonatos» en el portal tiene que
  // reconocer que el botón funcionó, y «Cargando…» a secas no se lo dice.
  "login.entrandoDinamyt": "Entrando desde DINAMYT…",
  // Lo publico, debajo del formulario: se ve sin cuenta y es lo que busca
  // quien llega desde un cartel o un grupo de WhatsApp.
  "login.publica.intro": "¿Vienes a ver el campeonato? No hace falta cuenta.",
  "login.publica.boton": "Elegir tatami",
  "login.o": "o",
  "login.correo": "Correo electrónico",
  "login.contrasena": "Contraseña",
  "login.entrar": "Iniciar sesión",
  "login.verificando": "Verificando…",
  "login.errorConexion": "Error de conexión con el servidor",
  // Se aterriza aquí viniendo de «Salir». La frase dice de CUÁNTAS sesiones se
  // salió: en el modo local no hay ningún DINAMYT que cerrar.
  // Las tres puertas que llevan a DINAMYT: aqui no se crea ninguna cuenta
  // ni se guarda ninguna contrasena que recuperar.
  "login.olvidada": "¿Olvidaste tu contraseña?",
  "login.sso": "Entrar con el portal DINAMYT",
  "login.ssoSoloEnEstePc": "Desde otro dispositivo no se puede entrar con DINAMYT: la sesión solo vuelve al propio PC del evento. Ábrelo en ese PC como http://localhost:3000, o entra aquí con el usuario y la contraseña de esta instalación.",
  "login.sinCuenta": "¿No tienes cuenta?",
  "login.registrate": "Regístrate en DINAMYT",
  "login.sesionCerrada": "Cerraste tu sesión.",
  "login.sesionCerradaDinamyt": "Cerraste tu sesión de Campeonatos y la de DINAMYT.",
  // ── El pie de página ──
  "pie.privacidad": "Privacidad",
  "pie.ayuda": "¿Necesitas ayuda?",
  "pie.derechos": "Todos los derechos reservados.",
  "pie.nota": "DINAMYT Campeonatos es una obra protegida por el derecho de autor.",
  "pie.ia": "Desarrollado con asistencia de inteligencia artificial.",

  // Panel del juez
  "juez.bienvenido": "Bienvenido,",
  "juez.misTatamis": "Mis tatamis asignados",
  "juez.instruccion": "Toca tu tatami para entrar con el rol que te asignó el administrador.",
  "juez.entrar": "Entrar →",
  "juez.tatami": "Tatami",
  "juez.cargando": "Cargando tus asignaciones...",
  "juez.sinAsignacion": "Aún no tienes un tatami asignado.",
  "juez.sinAsignacionDesc":
    "Pide al administrador del campeonato que te asigne a un tatami con tu rol de juez. Cuando lo haga, aparecerá aquí — recarga la página o vuelve a entrar.",
  "juez.offline":
    "📴 Sin conexión — mostrando tus tatamis guardados. Toca el tuyo para volver a tu pantalla de registro local.",
  "rol.arbitro": "Juez Central",
  "rol.j1": "Juez Esquina 1",
  "rol.j2": "Juez Esquina 2",
  "rol.j3": "Juez Esquina 3",
  "rol.j4": "Juez Esquina 4",

  // Pantalla pública (selección de tatami)
  "pantalla.sub": "Pantalla pública · acceso libre, sin cuenta",
  "pantalla.cargando": "Cargando campeonatos...",
  "pantalla.errorConexion": "No se pudo conectar con el servidor.",
  "pantalla.sinCampeonatos": "No hay campeonatos activos en este momento.",
  "pantalla.pasoCampeonato": "1. Campeonato",
  "pantalla.selecciona": "Selecciona el campeonato",
  "pantalla.pasoTatami": "2. Tatami",
  "pantalla.sinTatamis": "Este campeonato no tiene tatamis activos.",
  "pantalla.tatami": "Tatami",
  "pantalla.loginJuez": "Iniciar sesión como juez",

  // Acceso directo por QR
  "acceso.incompleto": "El código QR está incompleto. Pide al administrador que genere uno nuevo.",
  "acceso.invalido":
    "El código QR expiró o no es válido. Pide al administrador que genere uno nuevo, o inicia sesión con tu usuario y contraseña.",
  "acceso.irLogin": "Ir al inicio de sesión",
  "acceso.entrando": "Entrando a tu tatami…",

  // Comunes (botones y estados repetidos en varias pantallas)
  "comun.cargando": "Cargando…",
  "comun.crear": "Crear",
  "comun.cancelar": "Cancelar",
  "comun.editar": "Editar",
  "comun.cerrar": "Cerrar",
  "comun.guardar": "Guardar",
  "comun.guardarCambios": "Guardar cambios",
  "comun.eliminar": "Eliminar",
  "comun.quitar": "Quitar",
  "comun.volver": "← Volver",
  "comun.activo": "Activo",
  "comun.inactivo": "Inactivo",
  "comun.activar": "Activar",
  "comun.desactivar": "Desactivar",
  "comun.reactivar": "Reactivar",
  "comun.por": "por",
  "comun.tatamis": "tatamis",
  "comun.jueces": "jueces",

  // Campos de formulario compartidos
  "campo.verContrasena": "Mostrar contraseña",
  "campo.ocultarContrasena": "Ocultar contraseña",

  // Página no encontrada (404)
  "e404.codigo": "404",
  "e404.titulo": "Esta pantalla no existe",
  "e404.desc":
    "La dirección que abriste no corresponde a ninguna pantalla de DINAMYT. Puede que el enlace esté mal copiado o que la página se haya movido.",
  "e404.ruta": "Dirección que pediste",
  "e404.inicio": "Ir al inicio",
  "e404.volver": "← Volver atrás",
  "e404.pantalla": "📺 Pantalla pública",

  // Modo mantenimiento (lo activa el superadmin antes de actualizar)
  "mant.titulo": "Estamos actualizando DINAMYT",
  "mant.desc":
    "El sistema está en mantenimiento por unos minutos. Tus datos están guardados; vuelve a entrar cuando termine.",
  "mant.reintentar": "Reintentar",
  "mant.comprobando": "Comprobando...",
  "mant.aviso": "No cierres esta pantalla: se reactiva sola al terminar.",
  "mant.panel": "Modo mantenimiento",
  "mant.panelDesc":
    "Cierra la aplicación para todos menos para ti (el superadmin). Actívalo antes de subir una actualización: quien esté conectado ve un aviso en vez de quedarse a medias.",
  "mant.estadoActivo": "Activo — solo tú puedes entrar",
  "mant.estadoInactivo": "Inactivo — la aplicación está abierta",
  "mant.activar": "Activar mantenimiento",
  "mant.desactivar": "Desactivar mantenimiento",
  "mant.mensajeLabel": "Aviso que verán los usuarios (opcional)",
  "mant.activadoOk": "Modo mantenimiento activado.",
  "mant.desactivadoOk": "Modo mantenimiento desactivado.",
  "mant.error": "No se pudo cambiar el modo mantenimiento.",
  "mant.desde": "Activo desde",
  "mant.confActivar.titulo": "¿Activar el modo mantenimiento?",
  "mant.confActivar.mensaje":
    "Los jueces, maestros y pantallas públicas dejarán de poder usar la aplicación hasta que lo desactives. Tú seguirás entrando con normalidad.",

  // La organización del ecosistema (F4 de PLAN-CAMPEONATOS)
  "org.etiqueta": "Organización",
  "org.todas": "Todas (superadministrador)",
  "org.noConsta": "No consta: se sabrá la próxima vez que entres desde DINAMYT",
  "org.sinNombre": "Organización sin nombre",
  "org.informe.titulo": "Administradores por organización",
  "org.informe.ayuda":
    "La regla es un solo administrador por organización. A quien entra por primera vez ya se le aplica; a quien ya estaba no se le toca nada. Estas son las organizaciones con más de uno: decide en cada una quién se queda con la consola.",
  "org.informe.admins": "{n} administradores",
  "org.informe.sinOrg": "{n} administrador(es) aún sin organización (se sabrá cuando entren desde DINAMYT):",
  "org.informe.conUno": "{n} organización(es) con un solo administrador.",
  "org.traspaso.pasar": "Pasar todo lo de",
  "org.traspaso.a": "a",
  "org.traspaso.ver": "Ver qué se mueve",
  "org.traspaso.seMueven": "Se mueven:",
  "org.traspaso.nada": "nada (ese workspace está vacío)",
  "org.traspaso.choques": "No se puede todavía: {n} ficha(s) con el mismo documento en los dos. Corrígelas antes:",
  "org.traspaso.aplicar": "Traspasar",
  "org.traspaso.confirmarTitulo": "¿Traspasar el workspace?",
  "org.traspaso.confirmar": "Todo lo de {de} —campeonatos, fichas, llaves, resultados y su gente— pasa a ser de {a}. No se deshace desde aquí.",
  "org.traspaso.hecho": "Hecho: ahora todo es de {a}. Puedes desactivar al otro administrador desde la lista de usuarios.",
  "org.traspaso.error": "No se pudo hacer el traspaso.",

  // Panel de administración (principal)
  "admin.panel": "Panel de administración",
  "admin.tab.campeonatos": "Campeonatos",
  "admin.tab.jueces": "Jueces / Usuarios",
  "admin.tab.competidores": "Competidores",
  "admin.camp.nuevo": "+ Nuevo campeonato",
  "admin.camp.buscar": "Buscar campeonato por nombre...",
  "admin.camp.filtroAria": "Filtrar campeonatos por estado",
  "admin.filtro.todos": "Todos",
  "admin.filtro.activos": "Activos",
  "admin.filtro.inactivos": "Inactivos",
  "admin.camp.crear.titulo": "Crear campeonato",
  "admin.camp.nombre": "Nombre del campeonato",
  "admin.camp.desc": "Descripción (opcional)",
  "admin.camp.tatamisLabel": "Tatamis:",
  "admin.camp.max10": "máximo 10",
  "admin.camp.creando": "Creando…",
  "admin.camp.vacio": "No hay campeonatos creados. Crea uno para empezar.",
  "admin.camp.sinCoincidencias": "Ningún campeonato coincide con los filtros.",
  "admin.camp.oculto": " · oculto para el público",
  "admin.camp.verDetalles": "Ver detalles →",
  "admin.camp.desactivadoMsg": "\"{nombre}\" desactivado: el público ya no lo verá.",
  "admin.camp.activadoMsg": "\"{nombre}\" activado: visible para el público.",
  "admin.camp.errorEstado": "Error al cambiar el estado del campeonato",
  "admin.camp.creado": "Campeonato creado exitosamente",
  "admin.camp.errorCrear":
    "Error al crear el campeonato. Si el servidor estaba dormido puede tardar ~1 min en despertar: revisa la lista antes de reintentar.",
  "admin.usuarios.titulo": "Usuarios",
  "admin.usuarios.nuevo": "+ Crear usuario",
  "admin.usuarios.crear.titulo": "Crear usuario",
  "admin.usuarios.nombre": "Nombre completo",
  "admin.usuarios.correo": "Correo electronico",
  "admin.usuarios.contrasena": "Contraseña",
  "admin.usuarios.soloJueces":
    "El nuevo usuario se creará como juez de tu equipo. Solo el superadministrador puede crear administradores.",
  "admin.usuarios.buscar": "Buscar por nombre o correo...",
  "admin.usuarios.filtroAria": "Filtrar por tipo de usuario",
  "admin.usuarios.filtro.todos": "Todos los tipos",
  "admin.usuarios.filtro.admins": "Administradores",
  "admin.usuarios.filtro.jueces": "Jueces",
  "admin.usuarios.mostrarInactivos": "Mostrar inactivos",
  "admin.usuarios.agregado": "Agregado",
  "admin.usuarios.editarA": "Editar a {nombre}",
  "admin.usuarios.nuevaContrasena": "Nueva contraseña (dejar vacío para no cambiarla)",
  "admin.usuarios.rolLabel": "Rol:",
  "admin.usuarios.notaReset":
    "Si el juez olvidó su contraseña, escríbele una nueva aquí y comunícasela: este restablecimiento solo lo puede hacer un administrador.",
  "admin.usuarios.notaPropio": " No puedes cambiar tu propio rol.",
  "admin.usuarios.notaRolCambio": " Al volver administrador a un juez se liberan sus asignaciones de tatami.",
  "admin.usuarios.actualizado": "Usuario actualizado correctamente",
  "admin.usuarios.errorActualizar": "Error al actualizar el usuario",
  "admin.usuarios.creado": "Usuario creado exitosamente",
  "admin.usuarios.altaDinamytNota": "La cuenta se crea en DINAMYT, dentro de tu organización, y el juez pone su contraseña con el enlace de invitación. Los maestros entran con su propia cuenta desde su club: invita a su club al campeonato.",
  "admin.usuarios.altaCorreo": "Juez dado de alta. DINAMYT le mandó un correo para poner su contraseña.",
  "admin.usuarios.altaExistente": "Juez dado de alta. Ya tenía cuenta de DINAMYT: entra con ella.",
  "admin.usuarios.altaEnlace": "Juez dado de alta. El correo no salió: mándale este enlace (por WhatsApp, por ejemplo) para que ponga su contraseña.",
  "admin.usuarios.enlaceTitulo": "Enlace de invitación · vence en {dias} días",
  "admin.usuarios.copiar": "Copiar enlace",
  "admin.usuarios.copiado": "Enlace copiado",
  "admin.usuarios.contrasenaEnDinamyt": "Es una cuenta de DINAMYT: su contraseña se cambia en DINAMYT.",
  "admin.usuarios.errorCrear": "Error al crear el usuario",
  "admin.usuarios.noPropio": "No puedes desactivar tu propio usuario",
  "admin.usuarios.desactivado": "Usuario desactivado",
  "admin.usuarios.reactivado": "Usuario reactivado",
  "admin.usuarios.errorEstado": "Error al cambiar el estado del usuario",
  "admin.usuarios.confDesactivar.titulo": "Desactivar usuario",
  "admin.usuarios.confDesactivar.mensaje":
    "¿Desactivar a {nombre}? No podrá iniciar sesión y se quitarán sus asignaciones de tatami.",

  // Detalle de campeonato (tatamis y asignaciones)
  "camp.activoPublico": "Activo (visible al público)",
  "camp.inactivoPublico": "Inactivo (oculto al público)",
  "camp.reportes": "Reportes",
  "camp.llaves": "Llaves",
  "camp.generarLlaves": "⚡ Generar llaves",
  "camp.editar.titulo": "Editar campeonato",
  "camp.actualizado": "Campeonato actualizado",
  "camp.errorActualizar": "Error al actualizar el campeonato",
  "camp.eliminar.titulo": "Eliminar campeonato",
  "camp.eliminar.mensaje":
    "¿Eliminar el campeonato \"{nombre}\"? Se eliminarán sus tatamis, asignaciones y llaves. Esta acción no se puede deshacer.",
  "camp.errorEliminar": "Error al eliminar el campeonato",
  "camp.desactivadoMsg": "Campeonato desactivado: el público ya no lo verá.",
  "camp.activadoMsg": "Campeonato activado: visible para el público.",
  "camp.tatamis.titulo": "Tatamis",
  "camp.tatamis.cantidad": "Nº de tatamis",
  "camp.tatamis.aplicar": "Aplicar",
  "camp.tatamis.ayuda":
    "Puedes cambiar cuántos tatamis tiene el campeonato mientras esté en preparación.",
  "camp.tatamis.bloqueado":
    "El número de tatamis solo se puede cambiar mientras el campeonato está en preparación.",
  "camp.tatamis.confirmar.titulo": "Reducir el número de tatamis",
  "camp.tatamis.confirmar.mensaje":
    "Se eliminarán los tatamis del {desde} al {hasta}. Los jueces asignados a ellos quedarán libres. Si alguno tiene llaves o combates, no se podrá borrar.",
  "camp.tatamis.error": "No se pudo cambiar el número de tatamis.",
  "camp.inscripciones.boton": "Inscripciones",
  "camp.inscripciones.aviso": "{n} solicitud(es) de inscripción por revisar.",
  "camp.inscripciones.revisar": "Revisar →",
  "camp.tatami": "Tatami",
  "camp.asignaciones": "Asignaciones",
  "camp.asignado": "Asignado",
  "camp.sinJueces": "Sin jueces asignados",
  "camp.seleccionaTatami": "Selecciona un tatami para ver sus asignaciones",
  "camp.qr.boton": "📱 QR",
  "camp.qr.tooltip":
    "QR de acceso directo: el juez lo escanea y entra a su rol sin escribir usuario ni contraseña",
  "camp.qr.titulo": "📱 Acceso directo de {nombre}",
  "camp.qr.rolLabel": "Rol:",
  "camp.qr.desc":
    "El juez escanea este código con la cámara del teléfono (conectado al WiFi del evento) y entra directo a su tatami, sin usuario ni contraseña. Vale por 72 horas.",
  "camp.qr.alt": "QR de acceso de {nombre}",
  "camp.qr.copiar": "Copiar enlace",
  "camp.qr.copiado": "Enlace copiado al portapapeles",
  "camp.qr.errorCopiar": "No se pudo copiar el enlace",
  "camp.qr.error": "No se pudo generar el QR de acceso",
  "camp.asignar.buscar": "Buscar juez por nombre o correo",
  "camp.asignar.seleccionado": "Seleccionado: {nombre} ({email})",
  "camp.asignar.sinResultados": "No hay jueces disponibles con esa búsqueda.",
  "camp.asignar.boton": "Asignar",
  "camp.asignar.abrir": "+ Asignar juez",
  "camp.asignar.completo":
    "Todos los roles de este tatami ya están asignados. Quita una asignación para liberar un rol.",
  "camp.asignar.ok": "Juez asignado correctamente",
  "camp.asignar.error": "Error al asignar juez",
  "camp.desasignar.ok": "Asignación eliminada",
  "camp.desasignar.error": "Error al quitar la asignación",
  "camp.abrirJC": "Abrir como Juez Central",

  // ── Alertas y modales compartidos (AlertSystem / ConfirmDialog) ──
  "alert.confirmar": "Confirmar",
  // ── Por que estos tres estan en minusculas y los del tatami no ─────────
  // Porque no son del tatami. Estos salen en el modal normal de la app —el
  // mismo que dice «Confirmar» y «Cancelar» al lado—, y ahi «ENTENDIDO» junto
  // a «Cancelar» se leia como dos botones de dos programas distintos. Lo que
  // se grita es el marcador (`tat.*` y las alertas a pantalla completa): eso
  // se proyecta en una pared y se lee a diez metros, y ahi las mayusculas son
  // legibilidad, no enfasis.
  "alert.entendido": "Entendido",
  "alert.cerrar": "CERRAR",
  "alert.volver": "Volver",
  "alert.esperandoCierre": "ESPERANDO CIERRE DEL JUEZ CENTRAL",
  "alert.esperandoJC": "ESPERANDO AL JUEZ CENTRAL",
  "alert.descalificado": "DESCALIFICADO",
  "alert.superioridad": "SUPERIORIDAD TÉCNICA",
  "alert.lidera": "{lider} lidera por {dif} puntos — El Juez Central evalúa",
  "alert.terminara1": "El combate terminará y",
  "alert.terminara2": "quedará como ganador por superioridad técnica.",
  "alert.confirmarGanador": "✓ CONFIRMAR GANADOR",
  "alert.reanudar": "▶ REANUDAR COMBATE",
  "alert.ganadorBtn": "🏆 GANADOR: {nombre}",

  // ── Tatami: comunes ──
  "tat.tatamiMayus": "TATAMI",
  "tat.combate": "Combate",
  "tat.figuras": "Figuras",
  "tat.cat": "CAT:",
  "tat.esquinas": "ESQUINAS",
  "tat.jcentral": "J. CENTRAL",
  "tat.conexiones": "Conexiones:",
  "tat.conectado": "Conectado",
  "tat.sinConexion": "Sin conexión",
  "tat.sinConexionLista": "⚠ Sin conexión: {roles}",
  "tat.deshacer": "↩ Deshacer",
  "tat.pendientes": "{n} pendiente(s)",
  "tat.combateNumPant": "Combate #{n}",
  "tat.combateNumTop": "COMBATE #{n}",
  "tat.envivo": "En vivo",
  "tat.desconectado": "Desconectado",

  // ── Tatami: página principal / topbar ──
  "tat.accionRechazada": "ACCIÓN RECHAZADA",
  "tat.sesion.titulo": "SESIÓN ABIERTA EN OTRO DISPOSITIVO",
  "tat.sesion.mensaje":
    "Tu rol de {rol} se conectó desde otra pantalla o dispositivo, así que esta quedó inactiva. Si eres tú, puedes retomar el control aquí.",
  "tat.sesion.retomar": "⟳ RETOMAR AQUÍ",
  "tat.rolNoDisponible": "Rol no disponible",
  "tat.offline.titulo": "📴 SIN CONEXIÓN CON EL SERVIDOR",
  "tat.offline.mensaje":
    "Reintentando automáticamente cada pocos segundos. Verifica que la ventana del backend esté abierta y que este equipo siga en la red del evento.",
  "tat.offline.reintentar": "⟳ Reintentar ahora",
  "tat.conectando": "Conectando con el tatami…",
  "tat.desactivadoPantalla": "ESTE TATAMI SE ENCUENTRA DESACTIVADO",
  "tat.desactivadoOverlay": "TATAMI DESACTIVADO",
  "tat.esperandoActivacion": "Esperando activación del Juez Central",
  "tat.activo": "ACTIVO",
  "tat.desactivado": "DESACTIVADO",
  "tat.desactivarTatami.titulo": "DESACTIVAR TATAMI",
  "tat.desactivarTatami.mensaje":
    "¿Estás seguro? La pantalla pública mostrará 'Desactivado' y los jueces no podrán puntuar.",
  "tat.volver.titulo": "VOLVER",
  "tat.volver.mensaje": "¿Volver al panel? Los puntos están guardados en el servidor y se pueden recuperar.",
  "tat.figCurso.titulo": "FIGURAS EN CURSO",
  "tat.figCurso.mensaje": "Guarda o resetea la categoría de figuras antes de cambiar a combate.",
  "tat.combCurso.titulo": "COMBATE EN CURSO",
  "tat.combCurso.mensaje":
    "Hay un combate activo con puntos o tiempo transcurrido. Debes guardar o resetear antes de cambiar la categoría.",
  "tat.offSelector": "📴 SIN CONEXIÓN · ¿Qué necesitas registrar?",
  "tat.offSelectorNota": "Aquí apuntas tus puntos en una libreta local.",

  // ── Tatami: registro local sin conexión ──
  "tat.off.pendiente": "📋 Registro local pendiente",
  "tat.off.sinConexion": "📴 Sin conexión — registro local activo",
  "tat.off.registro": "📋 Registro local ({n})",
  "tat.off.deshacerUltimo": "↩ Deshacer último",
  "tat.off.siBorrar": "✓ Sí, borrar todo",
  "tat.off.borrar": "Borrar registro",

  // ── Tatami: juez de esquina (combate) ──
  "tat.juez.noParticipa": "{rol} no participa en este combate",
  "tat.juez.noParticipaDesc":
    "El Juez Central configuró el combate con {n} jueces de esquina. Tus puntos no contarían en el marcador.",
  "tat.juez.misPuntos": "Mis puntos",
  "tat.juez.offDesc":
    "Tus puntos se están guardando en este teléfono (sobreviven aunque recargues). Al volver la conexión se envían solos a la mesa.",
  "tat.juez.reconectadoDesc":
    "Recuperaste la conexión: tu registro ya se envió a la mesa. El Juez Central lo aplicará o descartará y esta libreta se limpiará sola.",
  "tat.flash.registroEnviado": "REGISTRO ENVIADO A LA MESA",
  "tat.flash.mesaAplico": "LA MESA APLICÓ TU REGISTRO",
  "tat.flash.mesaDescarto": "LA MESA DESCARTÓ TU REGISTRO",
  "tat.flash.nombresRequeridos": "NOMBRES REQUERIDOS",
  "tat.flash.combateFinalizado": "COMBATE FINALIZADO",
  "tat.flash.nadaDeshacer": "NADA QUE DESHACER",
  "tat.flash.oroBloqueado": "PUNTO DE ORO BLOQUEADO",
  "tat.flash.tiempoAgotado": "TIEMPO AGOTADO — PULSA REINICIAR",
  "tat.flash.combateGuardado": "COMBATE GUARDADO",
  "tat.oroEsperaJuez": "🏆 Punto de oro en espera de aprobación del Juez Central",
  "tat.cerradoEsperaJuez": "🏆 Combate finalizado — esperando al Juez Central",

  // ── Tatami: Juez Central (combate) ──
  "tat.jc.oroPorAprobar": "PUNTO DE ORO POR APROBAR",
  "tat.jc.oroPara": "Punto para",
  "tat.jc.elCompetidor": "el competidor",
  "tat.jc.oroNoSumado": "no está sumado",
  "tat.jc.oroDesc1": ". Aún",
  "tat.jc.oroDesc2":
    " al marcador: si lo apruebas se suma, se declara el ganador y el combate finaliza; si lo rechazas se descarta y el combate continúa.",
  "tat.jc.aprobarFinalizar": "✓ APROBAR Y FINALIZAR",
  "tat.jc.rechazarContinuar": "✕ RECHAZAR Y CONTINUAR",
  "tat.jc.offDesc":
    "Sin conexión: tus puntos especiales y faltas se guardan en este dispositivo. Cronometra manualmente; el detalle completo está al final de esta pantalla.",
  "tat.jc.reconectadoDesc":
    "Recuperaste la conexión. Concilia el registro del final de esta pantalla con la mesa (aplica puntos/faltas con los botones normales o declara el ganador) y luego bórralo allí.",
  "tat.jc.propuestas.titulo": "📥 Registro local de jueces — por resolver",
  "tat.jc.propuestas.desc":
    "Estos puntos se anotaron sin conexión. Al aplicarlos se suman al marcador ACTUAL con su detalle en el log; al descartarlos queda constancia.",
  "tat.jc.propuestas.anotaciones": "anotación(es)",
  "tat.jc.aplicarReg.titulo": "APLICAR REGISTRO LOCAL",
  "tat.jc.aplicarReg.mensaje":
    "Se sumarán {n} punto(s) de {rol} al marcador actual, con su detalle en el log.",
  "tat.jc.aplicarReg.confirmar": "APLICAR",
  "tat.jc.aplicarBtn": "✓ Aplicar al marcador",
  "tat.jc.descartarReg.titulo": "DESCARTAR REGISTRO LOCAL",
  "tat.jc.descartarReg.mensaje":
    "El registro de {rol} se descartará sin sumar puntos (quedará constancia en el log).",
  "tat.jc.descartarReg.confirmar": "DESCARTAR",
  "tat.jc.descartarBtn": "Descartar",
  "tat.jc.cerradoBanner1": "🏆 Combate finalizado — Ganó",
  "tat.jc.cerradoBanner2": "Guarda con NUEVO COMBATE o descarta con REINICIO TOTAL.",
  "tat.jc.nombreHong": "Nombre Hong (requerido)",
  "tat.jc.nombreChung": "Nombre Chung (requerido)",
  "tat.jc.ingresaNombres": "⚠️ Ingresa los nombres antes de iniciar el cronómetro",
  "tat.jc.pausa": "PAUSA",
  "tat.jc.iniciar": "INICIAR",
  "tat.jc.reiniciarCrono": "REINICIAR",
  "tat.jc.nombresReq.titulo": "NOMBRES REQUERIDOS",
  "tat.jc.nombresReq.crono":
    "Debes ingresar el nombre de ambos competidores antes de iniciar el cronómetro. El nombre aparecerá en la pantalla pública y en los reportes.",
  "tat.jc.nombresReq.ganador": "Debes ingresar el nombre de ambos competidores antes de declarar un ganador.",
  "tat.jc.nombresReq.dq": "Debes ingresar el nombre de ambos competidores antes de descalificar.",
  "tat.jc.config": "Configuración del combate",
  "tat.jc.jueces": "Jueces:",
  "tat.jc.puntosJC": "Puntos del Juez Central",
  "tat.jc.faltas": "Faltas",
  "tat.jc.finalizar": "Finalizar combate · decisión / descalificación",
  "tat.jc.decision": "Decisión del Juez Central",
  "tat.jc.superioridadHong": "Superioridad Hong",
  "tat.jc.superioridadChung": "Superioridad Chung",
  "tat.jc.ganadorHong": "Ganador Hong",
  "tat.jc.ganadorChung": "Ganador Chung",
  "tat.jc.dqDirecta": "Descalificación directa",
  "tat.jc.dqHong": "Descalificar HONG",
  "tat.jc.dqChung": "Descalificar CHUNG",
  "tat.motivo.noPresentacion": "Motivo: No presentación (walkover)",
  "tat.motivo.conducta": "Motivo: Conducta antideportiva",
  "tat.motivo.decision": "Motivo: Decisión del Juez Central",
  "tat.jc.declarar.mensaje":
    "¿Declarar ganador a {nombre}? Esta decisión pausará el combate y bloqueará todas las pantallas hasta que el Juez Central cierre la alerta.",
  "tat.jc.declarar.confirmar": "DECLARAR GANADOR",
  "tat.jc.dq.titulo": "DESCALIFICACIÓN",
  "tat.jc.dq.mensaje":
    "¿Descalificar a {nombre} ({color}) por \"{motivo}\"? {rival} quedará como ganador y el combate se cerrará.",
  "tat.jc.dq.confirmar": "DESCALIFICAR",
  "tat.jc.guardarNuevo.titulo": "GUARDAR Y NUEVO COMBATE",
  "tat.jc.guardarNuevo.mensaje": "¿Guardar este combate e iniciar uno nuevo? Los puntos quedarán registrados en el reporte.",
  "tat.guardarNuevoLabel": "GUARDAR + NUEVO",
  "tat.jc.reiniciarMarcador.titulo": "REINICIAR MARCADOR",
  "tat.jc.reiniciarMarcador.mensaje":
    "¿Reiniciar el marcador? Los puntos se perderán. Usa 'Guardar + Nuevo' si quieres conservarlos.",
  "tat.reiniciarLabel": "REINICIAR",
  "tat.jc.deshacerHong": "↩ Deshacer Hong",
  "tat.jc.deshacerChung": "↩ Deshacer Chung",
  "tat.guardarNuevoBtn": "Guardar + Nuevo",
  "tat.jc.reinicioTotal": "Reinicio total",
  "tat.jc.historial.titulo": "Puntos del combate · anular",
  "tat.jc.anular.titulo": "ANULAR PUNTO",
  "tat.jc.anular.mensaje":
    "¿Anular \"{punto}\" ({pts}) de {juez} para {nombre}? Quedará constancia en el registro del combate.",
  "tat.jc.anular.confirmar": "ANULAR",
  "tat.jc.anularBtn": "Anular",
  "tat.jc.historial.nota":
    "Anula un punto o falta específico, no solo el último. Las decisiones de ganador no se anulan aquí (usa Reinicio total si el combate quedó mal cerrado).",
  "tat.jc.log.titulo": "Registro del combate",
  "tat.jc.log.nota":
    "Hora real · tiempo del cronómetro (⏱ corriendo / ⏸ en pausa) · acción. Registro completo desde el inicio del combate; se archiva al usar GUARDAR + NUEVO.",
  "tat.jc.cronoCorriendo": "Cronómetro corriendo",
  "tat.jc.cronoPausa": "Cronómetro en pausa",

  // ── Tatami: combate por rondas ──
  "tat.r.descanso": "Descanso",
  "tat.r.rondaPara": "{ronda} para {nombre}",
  "tat.r.rondasGanadas": "Rondas ganadas: {n} de {total}",
  "tat.r.parada.tiempo": "Fin del tiempo",
  "tat.r.parada.diferencia": "{n} puntos de diferencia",
  "tat.r.parada.central": "Ronda detenida",
  "tat.r.propuestas.desc":
    "Se anotaron sin conexión. Un punto es de varios jueces, así que no se suman solos: compáralos, corrige el marcador si hace falta y descártalos.",
  "tat.r.juez.conto": "Contó",
  "tat.r.juez.faltaOtro": "Lo marcaron {n} de {total} jueces",
  "tat.r.juez.faltanNombres": "Esperando los nombres de los competidores.",
  "tat.r.juez.prueba": "Todavía no empieza: lo que marques ahora es de prueba.",
  "tat.r.juez.parada": "Ronda parada. Un golpe del final todavía se puede marcar.",
  "tat.r.juez.descanso": "En el descanso no se puntúa.",
  "tat.r.juez.reconectado":
    "Recuperaste la conexión: tu registro ya se envió a la mesa. El Juez Central lo leerá y esta libreta se limpiará sola.",
  "tat.r.jc.iniciar": "▶ Iniciar {ronda}",
  "tat.r.jc.reanudar": "▶ Reanudar",
  "tat.r.jc.acabar": "Acabar la ronda",
  "tat.r.jc.cerrar": "Cerrar {ronda}: gana {nombre}",
  "tat.r.jc.cerrarCombate": "Cerrar {ronda}: {nombre} gana el combate",
  "tat.r.jc.laGana": "La gana {nombre}",
  "tat.r.jc.seguir": "▶ Seguir la ronda",
  "tat.r.jc.seguirNota": "En semifinales y finales de mayores no se corta: síguela.",
  "tat.r.jc.saltarDescanso": "Saltar el descanso",
  "tat.r.jc.reabrir": "↩ Reabrir {ronda}",
  "tat.r.jc.reabrirCombate": "↩ Reabrir el combate",
  "tat.r.jc.gano": "🏆 Ganó {nombre}",
  "tat.r.jc.por.puntos": "Va para {nombre}, {hong}–{chung}.",
  "tat.r.jc.por.giro": "Empate a {n}. Va para {nombre} por los puntos con giro, {hong}–{chung}.",
  "tat.r.jc.por.faltas": "{rival} llegó a {n} faltas: va para {nombre}.",
  "tat.r.jc.por.jueces": "Empate a {n}, también en los puntos con giro. Deciden los jueces: que señalen un lado.",
  "tat.r.jc.faltas": "Faltas · el punto es del rival",
  "tat.r.jc.alFinal": "salir, caer o evitar, últimos {n}\u00a0s",
  "tat.r.jc.formato": "{nombre} · al mejor de {n} rondas",
  "tat.r.jc.corregir": "Corregir puntos",
  "tat.r.jc.corregirNota":
    "Solo tras reunirte con los jueces. Para corregir una ronda ya cerrada, reábrela antes.",
  "tat.r.jc.sueltos": "Toques sin coincidir",
  "tat.r.jc.sueltosN": "{n} sin coincidir",
  "tat.r.jc.duracion": "Duración:",
  "tat.r.jc.reiniciarReloj": "Reiniciar el reloj",
  "tat.r.jc.historial": "Puntos de la ronda · anular",
  "tat.r.jc.historialNota":
    "Anula el punto o la falta que quieras de la ronda abierta. Para tocar una ronda ya cerrada, reábrela antes.",
  "tat.r.jc.sinConexion":
    "Sin conexión: tus faltas se guardan en este dispositivo. Cronometra manualmente; el detalle completo está al final de esta pantalla.",
  "tat.r.jc.reconectado":
    "Recuperaste la conexión. Pasa al marcador lo que apuntaste, que está al final de esta pantalla, y luego bórralo allí.",

  // ── Tatami: figuras (Juez Central) ──
  "tat.fig.categoriaAria": "Categoría de figuras",
  "tat.fig.selectCategoria": "— Selecciona la categoría —",
  "tat.fig.eligeCategoria": "⚠️ Elige una categoría para agregar competidores y comenzar.",
  "tat.fig.descPlaceholder": "Descripción pública (opc.) — ej: Intermedios 15-17 años",
  "tat.fig.jcTatami": "Juez Central · Tatami {n}",
  "tat.fig.cerrarPuntuacion": "Cerrar puntuación",
  "tat.fig.errorCategoria": "Ingresa el nombre de la categoría usando solo letras y espacios.",
  "tat.fig.completas": "Puntuaciones completas — podio visible",
  "tat.fig.podioAparece": "El podio aparece al completar todas las puntuaciones",
  "tat.fig.competidores": "Competidores",
  "tat.fig.agregarBtn": "+ Agregar",
  "tat.fig.maxAlcanzado": "Máximo {n} competidores alcanzado.",
  "tat.fig.nombreComp": "Nombre del competidor",
  "tat.fig.club": "Club / Equipo (opc.)",
  "tat.fig.agregar": "Agregar",
  "tat.fig.especialLabel": "Categoría especial — recibe su propio primer puesto sin afectar el podio del resto",
  "tat.fig.especial": "Especial",
  "tat.fig.desempate": "Desempate",
  "tat.fig.reevaluando": "Reevaluando",
  "tat.fig.enTurno": "EN TURNO",
  "tat.fig.titleCalificado": "Ya fue calificado por completo (sus notas son inmutables)",
  "tat.fig.titleDesempate": "Desempate en curso: solo los empatados pueden presentarse",
  "tat.fig.titlePendiente": "El competidor en turno aún tiene puntuaciones pendientes",
  "tat.fig.turnoCurso.titulo": "TURNO EN CURSO",
  "tat.fig.turnoCurso.mensaje":
    "No puedes activar otro competidor: al competidor en turno le falta la puntuación de algún juez. Espera a que todos confirmen.",
  "tat.fig.activar": "ACTIVAR",
  "tat.fig.eliminarTitle": "Eliminar competidor",
  "tat.fig.eliminar.titulo": "ELIMINAR COMPETIDOR",
  "tat.fig.eliminar.mensaje": "¿Estás seguro de eliminar a \"{nombre}\"{club}?{notas} Esta acción no se puede deshacer.",
  "tat.fig.eliminar.notas": " Se perderán las puntuaciones que ya le registraron los jueces.",
  "tat.fig.eliminar.confirmar": "ELIMINAR",
  "tat.fig.agregaComp": "Agrega competidores para comenzar",
  "tat.fig.criterios": "Criterios de puntuación",
  "tat.fig.empatePuesto": "Empate en el puesto {n} — deben desempatar",
  "tat.fig.reevaluarBtn": "Reevaluar",
  "tat.fig.reevaluar.titulo": "REEVALUAR EMPATE",
  "tat.fig.reevaluar.mensaje":
    "Presentación de desempate para: {nombres}. Se limpiarán SOLO sus puntuaciones para que los jueces los evalúen de nuevo; el podio se ocultará hasta completar. La categoría especial no se afecta y quedará constancia en el reporte.",
  "tat.fig.reevaluar.confirmar": "REEVALUAR",
  "tat.fig.guardarNueva.titulo": "GUARDAR Y NUEVA CATEGORÍA",
  "tat.fig.guardarNueva.mensaje":
    "¿Guardar \"{nombre}\" e iniciar una nueva categoría? El ranking y las puntuaciones quedarán registrados en el reporte.",
  "tat.fig.agregaAntes": "Agrega competidores antes de guardar.",
  "tat.fig.reiniciar.titulo": "REINICIAR FIGURAS",
  "tat.fig.reiniciar.mensaje":
    "¿Reiniciar la categoría de figuras? Se perderán los competidores y todas las puntuaciones. Usa 'Guardar + Nuevo' si quieres conservarlas.",
  "tat.reiniciarBtn": "Reiniciar",
  "tat.fig.podioAuto":
    "El podio aparecerá automáticamente en la pantalla pública cuando todos los competidores hayan sido calificados en todos sus criterios.",
  "tat.fig.log": "Registro",

  // ── Tatami: figuras (juez de esquina) ──
  "tat.fig.notaRango": "La puntuación debe estar entre 0.00 y {max}.",
  "tat.fig.jcNombreValido": "El Juez Central debe ingresar un nombre de categoría válido.",
  "tat.fig.notaFormato": "Ingresa la puntuación con números, por ejemplo 875 para 8.75.",
  "tat.fig.califica": "CALIFICA:",
  "tat.fig.maxPts": "Max",
  "tat.fig.soloNumeros1": "Escribe solo los números:",
  "tat.fig.soloNumeros2": "se convierte en",
  "tat.fig.guardada": "✓ PUNTUACIÓN GUARDADA:",
  "tat.fig.guardarPuntuacion": "✓ GUARDAR PUNTUACIÓN",
  "tat.fig.noParticipa": "{rol} no participa en esta categoría",
  "tat.fig.noParticipaDesc":
    "El Juez Central configuró las figuras con {n} jueces de esquina. Tu nota no contaría en el total.",
  "tat.fig.offDesc":
    "Sin conexión: anota aquí el competidor y tu nota; se guardan en este dispositivo aunque recargues. Cuando vuelva la conexión, ingrésalas por el flujo normal cuando el Juez Central active a cada competidor, o díctalas a la mesa.",
  "tat.fig.anotarLocal": "Anotar nota local",
  "tat.fig.notaEj": "Nota (ej: 8.50)",
  "tat.fig.guardarNota": "Guardar nota",
  "tat.fig.reconectadoDesc":
    "Recuperaste la conexión. Reingresa estas notas cuando el Juez Central active a cada competidor (o díctalas a la mesa) y luego borra el registro.",
  "tat.fig.jcOffDesc":
    "Sin conexión: anota aquí cada competidor y las notas que te dicten los jueces; se guardan en este dispositivo aunque recargues. Cuando vuelva la conexión, activa a cada competidor para que los jueces las ingresen.",
  "tat.fig.jcReconectadoDesc":
    "Recuperaste la conexión. Activa a cada competidor para que los jueces ingresen estas notas y luego borra el registro.",
  "tat.fig.esperandoNombre": "Esperando nombre de categoría...",
  "tat.fig.esperandoNombreDesc": "El Juez Central debe ingresar un nombre válido usando solo letras y espacios.",
  "tat.fig.esperandoComp": "Esperando competidores...",
  "tat.fig.esperandoCompDesc": "El Juez Central agregará los competidores.",
  "tat.fig.esperandoAuth": "Esperando autorización...",
  "tat.fig.esperandoAuthDesc": "El Juez Central debe activar el turno del competidor.",
  "tat.fig.sinCriterio": "No tienes un criterio asignado.",
  "tat.fig.sinCriterioDesc": "Este rol no está configurado en los criterios actuales.",

  // ── Tatami: pantalla pública ──
  "tat.pant.esperandoParticipantes": "Esperando participantes...",
  "tat.pant.enTurno": "En turno",
  "tat.pant.total": "Total",
  "tat.pant.puntuacionesCurso": "Puntuaciones en curso",
  "tat.pant.todasRegistradas": "Todas las puntuaciones registradas — esperando podio",
  "tat.pant.esperandoSiguiente": "Esperando al siguiente competidor",
  "tat.pant.catEspecial": "Categoría especial",
  "tat.pant.compartenPuesto": "Comparten puesto",
  "tat.pant.desempatePendiente": "Desempate pendiente",
  "tat.pant.proximo": "Próximo",
  "tat.pant.proximos": "Próximos:",
  "tat.pant.podioFinal": "🏆 Podio final",
  "tat.pant.sonidoOn": "🔊 Sonido ON",
  "tat.pant.sonidoOff": "🔇 Sonido OFF",
  "tat.pant.sonidoOnTitle": "Silenciar los sonidos de la pantalla",
  "tat.pant.sonidoOffTitle": "Activar sonidos (puntos, faltas, gong, turnos y podio)",

  // ── Competidores (página global) ──
  "comp.volverPanel": "← Volver al panel",
  "comp.titulo": "Competidores",
  "comp.desc":
    "Atletas registrados en el sistema. Desde aquí (o desde cada campeonato) los inscribes a competir; sus datos permiten generar las llaves automáticamente.",
  "comp.importarExcel": "📥 Importar Excel",
  "comp.nuevo": "+ Nuevo competidor",
  "comp.actualizado": "Competidor actualizado.",
  "comp.registrado": "Competidor registrado en el sistema.",
  "comp.errorGuardar": "No se pudo guardar el competidor.",
  "comp.desactivadoMsg": "\"{nombre}\" desactivado.",
  "comp.reactivadoMsg": "\"{nombre}\" reactivado.",
  "comp.errorEstado": "No se pudo cambiar el estado.",
  "comp.eliminar.titulo": "Eliminar competidor",
  "comp.eliminar.mensaje":
    "¿Eliminar a \"{nombre}\" del sistema? Se borran también sus inscripciones a campeonatos (las llaves ya sorteadas no cambian). Si solo quieres ocultarlo, usa \"Desactivar\".",
  "comp.eliminado": "Competidor eliminado.",
  "comp.errorEliminar": "No se pudo eliminar.",
  "comp.editarTitulo": "Editar competidor",
  "comp.nuevoTitulo": "Nuevo competidor",
  "comp.notaDatos":
    "Fecha de nacimiento, género, grupo de cinturón y peso son los datos que usa la generación automática de llaves para ubicarlo en su categoría. Puedes completarlos después.",
  "comp.guardando": "Guardando...",
  "comp.registrar": "Registrar",
  "comp.buscar": "Buscar por nombre, documento o club",
  "comp.verInactivos": "Ver inactivos",
  "comp.deTotal": "{n} de {total}",
  "comp.vacio": "Aún no hay competidores. Regístralos uno a uno o importa un Excel.",
  "comp.sinCoincidencias": "Ningún competidor coincide con la búsqueda.",
  "comp.especialTitle":
    "Categoría especial: en figuras recibe el 1er puesto sin afectar el ranking normal",
  "comp.especialBadge": "⭐ Especial",
  "comp.campeonatos": "campeonato(s)",
  "comp.doc": "Doc:",
  "comp.creadoEl": "Registrado:",
  "comp.actualizadoEl": "Actualizado:",
  "comp.anios": "años",
  "comp.masc": "Masc.",
  "comp.fem": "Fem.",
  "comp.cinturonLabel": "Cinturón",

  // ── Formulario de competidor ──
  "form.nombre": "Nombre completo *",
  "form.max": "(máx. {n})",
  "form.nombreMin": "(mín. {n})",
  "form.nombrePh": "Ej: Ana María Pérez",
  "form.documento": "Documento",
  "form.soloNumeros": "(solo números)",
  "form.documentoPh": "Identificación",
  "form.fechaNacimiento": "Fecha de nacimiento",
  "form.rangoEdad": "({min}–{max} años)",
  "form.genero": "Género",
  "form.sinDefinir": "Sin definir",
  "form.masculino": "Masculino",
  "form.femenino": "Femenino",
  "form.cinturon": "Cinturón",
  "form.grupoFlecha": "→ grupo {grupo}",
  "form.grupoAuto": "(el grupo se detecta solo)",
  "form.arte": "Arte marcial",
  "form.arteOtra": "Otra…",
  "form.arteOtraPh": "¿Cuál?",
  "form.cinturonPh": "Cinturón o grado",
  "form.grupo": "Grupo en el que compite",
  "form.grupoElige": "(viene de otra arte: elígelo tú)",
  "form.peso": "Peso (kg)",
  "form.rango": "({min}–{max})",
  "form.pesoPh": "Ej: 62.5",
  "form.club": "Club / Academia",
  "form.clubPh": "Ej: Club Dinamyt",
  "form.especialTitle":
    "En figuras, los competidores de categoría especial reciben el 1er puesto sin afectar el ranking normal.",
  "form.especial": "Categoría especial",
  "form.especialDesc":
    " — el sistema lo detecta al generar las llaves: en figuras recibe el 1er puesto sin afectar el ranking normal.",

  // ── Importar Excel ──
  "excel.titulo": "📥 Importar desde Excel",
  "excel.desc":
    "Sube una hoja .xlsx con los competidores. Usa la plantilla para conocer el formato: los existentes (mismo documento o nombre) se actualizan, los nuevos se registran{inscribe}.",
  "excel.descInscribe": " y todos quedan inscritos en este campeonato",
  "excel.plantilla": "⬇️ Descargar plantilla",
  "excel.plantillaError": "No se pudo descargar la plantilla.",
  "excel.archivoAria": "Archivo Excel de competidores",
  "excel.importando": "Importando...",
  "excel.importar": "Importar",
  "excel.importarError": "No se pudo importar el archivo.",
  "excel.resumen": "{creados} nuevos · {actualizados} actualizados",
  "excel.inscritos": " · {n} inscritos",
  "excel.fila": "Fila {fila}: {error}",
  "excel.masErrores": "... y {n} errores más",

  // ── Inscripciones por campeonato ──
  "ins.volver": "← Volver al campeonato",
  "ins.desc":
    "{n} inscritos. Inscribe atletas ya registrados, crea nuevos o importa la lista desde Excel; luego genera las llaves automáticamente.",
  "ins.inscrito": "{nombre} inscrito.",
  "ins.errorInscribir": "No se pudo inscribir.",
  "ins.registradoInscrito": "{nombre} registrado e inscrito.",
  "ins.errorRegistrar": "No se pudo registrar.",
  "ins.actualizada": "Inscripción actualizada.",
  "ins.errorActualizar": "No se pudo actualizar.",
  "ins.esteCompetidor": "este competidor",
  "ins.quitar.titulo": "Quitar inscripción",
  "ins.quitar.mensaje":
    "¿Quitar a \"{nombre}\" de este campeonato? El competidor sigue registrado en el sistema.",
  "ins.eliminada": "Inscripción eliminada.",
  "ins.errorQuitar": "No se pudo quitar la inscripción.",
  "ins.modalidades": "Modalidades en las que compite",
  "ins.inscribirRegistrado": "+ Inscribir registrado",
  "ins.panelRegistrado": "Inscribir un competidor registrado",
  "ins.sinDatos": "Sin datos de categorización",
  "ins.cambiar": "Cambiar",
  "ins.sinCandidatos":
    "No hay competidores disponibles con esa búsqueda (¿ya están todos inscritos?). Créalo con «Nuevo competidor».",
  "ins.pesoInscribir": "Peso al inscribir (opcional, kg):",
  "ins.pesoActual": "Actual: {peso}",
  "ins.inscribiendo": "Inscribiendo...",
  "ins.inscribir": "Inscribir",
  "ins.datosViejos.titulo": "⚠️ Datos actualizados hace {n} días",
  "ins.datosViejos.desc":
    "La última actualización de {nombre} fue el {fecha}. El peso y el cinturón pueden haber cambiado: verifícalos antes de inscribirlo en este campeonato, o continúa con los mismos datos.",
  "ins.actualizarInscribir": "✓ Actualizar e inscribir",
  "ins.continuarMismos": "Continuar con los mismos datos",
  "ins.datosAlDia": "✓ Datos al día (actualizados hace {n} día(s))",
  "ins.panelNuevo": "Nuevo competidor (se registra en el sistema y queda inscrito)",
  "ins.registrarInscribir": "Registrar e inscribir",
  "ins.filtrar": "Filtrar inscritos",
  "ins.vacio":
    "Aún no hay inscritos. Usa «Inscribir registrado», «Nuevo competidor» o importa la lista desde Excel.",
  "ins.eliminadoComp": "(competidor eliminado)",
  "ins.sinModalidades": "⚠ Sin modalidades",
  "ins.pesoInscripcion": "Peso de inscripción (kg):",
  "ins.pesoActualAtleta": "Actual del atleta: {peso}",
  "ins.sinDato": "Sin dato",

  // ── Pestañas por estado de la inscripción ──
  "ins.tab.pendientes": "Pendientes",
  "ins.tab.aceptadas": "Aceptadas",
  "ins.tab.rechazadas": "Rechazadas",
  "ins.tab.aria": "Estado de las inscripciones",
  "ins.pendientes.desc":
    "Solicitudes enviadas por los maestros. No cuentan como inscritos ni entran a las llaves hasta que las aceptes.",
  "ins.pendientes.vacio": "No hay solicitudes por revisar.",
  "ins.rechazadas.desc":
    "Solicitudes que denegaste. No participan, pero puedes reconsiderarlas.",
  "ins.rechazadas.vacio": "No hay solicitudes rechazadas.",
  "ins.rechazadas.motivo": "Motivo: {motivo}",
  "ins.rechazadas.sinMotivo": "Rechazada sin motivo registrado.",
  "ins.reconsiderar": "✓ Reconsiderar y aceptar",
  "ins.solicitadaEl": "Solicitada el {fecha}",
  "ins.filtrarEstado": "Filtrar en esta pestaña",

  // ── Sincronización entre el software local y el de internet ──
  "sync.exportar": "⬆️ Exportar",
  "sync.importar": "⬇️ Importar",
  "sync.exportando": "Exportando...",
  "sync.exportado": "Paquete descargado.",
  "sync.errorExportar": "No se pudo exportar el paquete.",
  "sync.exportarCampeonato": "⬆️ Exportar campeonato",
  "sync.exportarCampeonato.desc":
    "Descarga un archivo con TODO el campeonato para abrirlo en la otra instalación (la local del evento o la de internet). Las contraseñas nunca viajan en el paquete.",
  "sync.incluir": "Incluir en el paquete",
  "sync.incluir.usuarios": "Maestros y jueces (con sus tatamis asignados)",
  "sync.incluir.competidores": "Competidores e inscripciones",
  "sync.incluir.llaves": "Llaves generadas",
  "sync.paraElEvento": "Para el evento: cierra este campeonato aquí",
  "sync.paraElEvento.desc":
    "Desde que se descargue, en internet solo se podrá mirar: nadie toca inscripciones, llaves ni tatamis mientras el campeonato corre en el PC del evento. Déjalo sin marcar para una copia de prueba (el simulacro).",
  "sede.titulo": "Se está operando en el PC del evento",
  "sede.desc":
    "Cedido el {desde} por {por}. Aquí solo se puede mirar: inscripciones, llaves y tatamis están cerrados para que no haya dos versiones del campeonato. Devuélvelo cuando los resultados hayan subido.",
  "sede.devolver": "Devolver a la nube",
  "sede.devolver.titulo": "¿Devolver el campeonato a la nube?",
  "sede.devolver.mensaje":
    "Vuelve a poder editarse aquí. Hazlo solo cuando el evento haya terminado y sus resultados hayan subido: si el PC del evento sigue puntuando, habría dos versiones del campeonato.",
  "sede.devuelto": "El campeonato vuelve a operarse aquí.",
  "sede.cedido": "Paquete descargado. El campeonato queda cerrado aquí mientras corre en el PC del evento.",
  "sede.error": "No se pudo cambiar la sede del campeonato.",
  // La publicación en vivo (decisión 9): la llave del PC del evento
  "envivo.activa": "Publicación en vivo: el PC del evento publica sus resultados aquí cada pocos minutos (hasta el {hasta}).",
  "envivo.ultima": "Última instantánea recibida: {hora}",
  "envivo.ninguna": "Todavía no ha llegado ninguna instantánea.",
  "envivo.retirada": "Sin publicación en vivo: la llave se retiró o caducó. Los resultados suben al final (o con una bajada nueva del paquete, que entrega otra llave).",
  "envivo.retirar": "Retirar la llave",
  "envivo.retirar.titulo": "¿Retirar la llave de publicación?",
  "envivo.retirar.mensaje": "El PC del evento dejará de publicar aquí sus resultados durante el evento. Hazlo si crees que la llave (va dentro del paquete) está en manos de quien no debe. El campeonato sigue cerrado aquí y sus resultados subirán al final.",
  "envivo.retirada.ok": "Llave retirada: el PC del evento ya no puede publicar en vivo.",
  "envivo.retirar.error": "No se pudo retirar la llave.",
  "sync.llaveEnElPaquete": "Este campeonato ya está cerrado aquí: el paquete lleva la llave para publicar los resultados en vivo desde el PC del evento.",
  "sync.importarCampeonato": "⬇️ Importar campeonato",
  "sync.importarPanel.desc":
    "Sube el archivo .json exportado desde la otra instalación. Primero verás qué va a pasar; nada se guarda hasta que lo confirmes.",
  "sync.archivoAria": "Archivo .json del paquete",
  "sync.analizar": "Analizar archivo",
  "sync.analizando": "Analizando...",
  "sync.confirmar": "✓ Confirmar e importar",
  "sync.importando": "Importando...",
  "sync.vistaPrevia": "Esto es lo que va a pasar",
  "sync.origen": "Exportado por {admin} · {fecha}",
  "sync.sinCambios": "El paquete no trae nada nuevo: todo está ya igual aquí.",
  "sync.contadores": "{nuevos} nuevos · {actualizados} actualizados · {omitidos} omitidos",
  // El paquete trae la identidad del ecosistema de cada usuario (F6): sin ella
  // la fila importada queda sin enlace con su cuenta del portal.
  "sync.identidades": "Identidades del ecosistema",
  "sync.identidadesDetalle": "{enlazadas} enlazadas · {omitidas} sin enlazar",
  "sync.avisos": "Avisos",
  // De cuándo es la copia que corre en este PC (F6-bis). El sobre del paquete
  // ya traía el dato; lo que faltaba era que no se perdiera al confirmar.
  "sync.copia": "Copia traída de la VPS",
  "sync.copiaExportada": "exportada el {fecha}",
  "sync.copiaHace": "hace {horas} h",
  "sync.copiaDe": "por {admin}",
  "sync.copiaVieja": "Ha pasado más de un día desde que salió de la VPS. Si todavía hay red, vuelve a bajarla — en cuanto se active la primera llave ya no se puede.",
  "sync.modo": "Si el campeonato ya existe aquí",
  "sync.modo.fusionar": "Fusionar",
  "sync.modo.fusionar.desc":
    "Agrega lo que falte y actualiza lo que cambió. No borra nada.",
  "sync.modo.reemplazar": "Reemplazar",
  "sync.modo.reemplazar.desc":
    "Deja el campeonato igual al paquete, borrando las inscripciones y llaves pendientes que ya hubiera aquí.",
  "sync.forzar":
    "El evento ya empezó en esta instalación. Importar de todas formas (las llaves ya disputadas se conservan siempre).",
  "sync.errorImportar": "No se pudo importar el paquete.",
  "sync.seccion.usuarios": "Maestros y jueces",
  "sync.seccion.competidores": "Competidores",
  "sync.seccion.tatamis": "Tatamis",
  "sync.seccion.asignaciones": "Asignaciones de jueces",
  "sync.seccion.inscripciones": "Inscripciones",
  "sync.seccion.llaves": "Llaves",
  // La subida automática de resultados (F8 de PLAN-CAMPEONATOS)
  "subida.pendientes": "{n} campeonato(s) con resultados pendientes de subir a internet",
  "subida.alDia": "Los resultados de esta instalación están subidos a internet.",
  "subida.subirAhora": "Subir ahora",
  "subida.subiendo": "Subiendo…",
  "subida.destino": "Destino: {destino}",
  "subida.ultimoIntento": "último intento hace {min} min",
  "subida.ultimoError": "Último error: {error}",
  "subida.listo": "Resultados subidos a internet.",
  "subida.quedan": "Quedan {n} por subir: revisa el último error.",
  "subida.error": "No se pudieron subir los resultados.",
  "subida.motivo.sin_destino": "Esta instalación no tiene a dónde subir (falta CAMPEONATOS_ONLINE_URL, o no empieza por https://). Se pueden llevar a mano: Reportes → Exportar resultados.",
  "subida.motivo.subiendo": "Se están subiendo en este momento. En un minuto se actualiza.",
  "subida.motivo.sin_sesion": "Para subirlos, entra con tu cuenta de DINAMYT (hace falta internet): con tu sesión se suben solos.",
  "subida.motivo.en_combate": "Hay un combate en marcha: se suben cuando termine.",
  "subida.envivo.titulo": "Publicación en vivo",
  "subida.envivo.activa": "{nombre}: se publica en internet cada pocos minutos (hasta el {hasta}).",
  "subida.envivo.ultimo": "Último envío hace {min} min.",
  "subida.envivo.aunNada": "Todavía no se ha enviado nada (sin resultados o sin internet).",
  "subida.envivo.rechazada": "{nombre}: internet rechazó la llave (se retiró, caducó o el campeonato volvió a la nube). Los resultados suben al final, con tu sesión de DINAMYT.",
  "subida.envivo.caducada": "{nombre}: la llave de publicación caducó. Los resultados suben al final, con tu sesión de DINAMYT.",
  "subida.envivo.sinDestino": "{nombre}: el paquete trae la llave para publicar en vivo, pero falta CAMPEONATOS_ONLINE_URL (https) en la configuración de este PC.",

  // Clubes invitados (F5 de PLAN-CAMPEONATOS)
  "maestro.invitado": "Invitación",
  "maestro.organiza": "Organiza: {org}",
  "inv.titulo": "Clubes invitados",
  "inv.ayuda": "Los maestros de los clubes que invites verán este campeonato e inscribirán a sus alumnos, aunque sus cuentas no las hayas creado tú. Los maestros que creaste tú lo siguen viendo sin invitación.",
  "inv.ayudaSolo": "Solo inscriben los clubes de esta lista, también los de tus maestros de siempre (para ellos basta con invitar su club por nombre). Lo ya inscrito se queda.",
  "inv.soloInvitados": "Solo clubes invitados",
  "inv.errorSolo": "No se pudo cambiar. Inténtalo de nuevo.",
  "inv.ninguno": "Todavía no has invitado a ningún club.",
  "inv.invitar": "Invitar a un club",
  "inv.buscar": "Busca por nombre…",
  "inv.invitarBoton": "Invitar",
  "inv.invitarPorNombre": "Invitar a «{nombre}» por nombre",
  "inv.yaInvitado": "Ya invitado",
  "inv.afiliado": "Afiliado",
  "inv.retirar": "Retirar",
  "inv.soloNombre": "solo nombre",
  "inv.soloNombreAyuda": "Invitado por nombre, sin conexión con DINAMYT: queda anotado, pero no deja entrar a maestros de fuera de tu workspace.",
  "inv.sinDirectorio": "Sin conexión con el directorio de DINAMYT: se invita escribiendo el nombre, y esa invitación no abre la puerta a maestros de fuera de tu workspace.",
  "inv.estado.invitado": "Invitado",
  "inv.estado.aceptado": "Participa",
  "inv.estado.retirado": "Retirado",
  "inv.errorInvitar": "No se pudo invitar al club.",
  "inv.errorRetirar": "No se pudo retirar la invitación.",
  "sync.seccion.invitaciones": "Clubes invitados",
  "sync.exportarUsuarios": "⬆️ Exportar usuarios",
  "sync.importarUsuarios": "⬇️ Importar usuarios",
  "sync.exportarCompetidores": "⬆️ Exportar competidores",
  "sync.importarCompetidores": "⬇️ Importar competidores",

  // ── Generación automática de llaves ──
  "gen.titulo": "⚡ Generación automática de llaves —",
  "gen.desc":
    "1) Configura las categorías por modalidad. 2) Revisa cómo quedan repartidos los inscritos. 3) Genera las llaves con sorteo automático. El flujo manual de llaves sigue disponible y no se ve afectado.",
  "gen.pasoAria": "Paso",
  "gen.paso1": "1 · Categorías",
  "gen.paso2": "2 · Vista previa y generación",
  "gen.configGuardada": "Configuración guardada.",
  "gen.errorConfig": "No se pudo guardar la configuración.",
  "gen.errorPreview": "No se pudo calcular la vista previa.",
  "gen.confirm.titulo": "Generar llaves automáticamente",
  "gen.confirm.mensaje":
    "Se crearán llaves para {n} sección(es) con 2+ competidores{destino}.{resorteo} Las llaves creadas a mano y las activas/terminadas no se tocan.",
  "gen.confirm.tatamis": ", repartidas entre los tatamis",
  "gen.confirm.pool": ", en el pool (sin tatami)",
  "gen.confirm.resorteo": " Las llaves automáticas PENDIENTES se volverán a sortear.",
  "gen.confirm.generar": "Generar",
  "gen.errorGenerar": "No se pudieron generar las llaves.",
  "gen.sugerida":
    "Esta es la configuración sugerida. Ajústala a tu torneo (cinturones que compiten juntos, rangos de edad y cortes de peso) y guárdala.",
  "gen.guardarVer": "Guardar y ver vista previa →",
  "gen.soloGuardar": "Solo guardar",
  "gen.calculando": "Calculando secciones...",
  "gen.calcular": "Calcular vista previa",
  "gen.inscritos": "inscritos",
  "gen.seccionesCon": "secciones con competidores",
  "gen.listasPara": "listas para llave (2+)",
  "gen.avisos": "avisos",
  "gen.verVacias": "Ver secciones vacías",
  "gen.sinSeccion": "⚠ Competidores sin sección",
  "gen.sinSeccionNota":
    "Completa los datos del competidor (en Competidores) o ajusta las categorías para incluirlos, y recalcula.",
  "gen.ningunaSeccion":
    "Ninguna sección tiene competidores todavía. Inscribe atletas con sus datos completos y vuelve a calcular.",
  "gen.generarTitulo": "Generar llaves",
  "gen.repartir": "Repartir entre los tatamis",
  "gen.repartirDesc":
    " — asigna las llaves en rotación a los tatamis activos. Sin marcar, quedan en el pool para asignarlas a mano.",
  "gen.resortear": "Re-sortear las pendientes",
  "gen.resortearDesc":
    " — si una sección ya tiene llave automática pendiente, se elimina y se sortea de nuevo (útil tras cambiar inscritos). Las activas/terminadas y las manuales nunca se tocan.",
  "gen.generando": "Generando...",
  "gen.generarBtn": "⚡ Generar llaves",
  "gen.recalcular": "Recalcular",
  "gen.verLlaves": "Ver llaves del campeonato →",
  "gen.competidores": "competidores",
  "gen.omitidas": "{n} sección(es) omitida(s)",
  "gen.incluir": "Incluir en la generación",
  "gen.genero": "Género",
  "gen.generoSeparado": "Masculino y femenino por separado",
  "gen.generoMixto": "Mixto (una sola rama)",
  "gen.cinturones": "Cinturones",
  "gen.cinturonesHint":
    "Elige un rango y agrégalo como etiqueta. Sin etiquetas, todos los cinturones compiten juntos.",
  "gen.edades": "Edades (años cumplidos)",
  "gen.edadesDelAnio": "Edades (la que cumplen ese año)",
  "gen.edadesHint":
    "Escribe desde/hasta y agrega: 12 a 14 → «12-14» · solo desde 18 → «18+» · solo hasta 11 → «-11». Sin etiquetas, todas las edades juntas.",
  "gen.pesos": "Pesos (kg)",
  "gen.pesosHint":
    "Igual que la edad: 50 a 60 → «50-60» · solo desde 70 → «70+» · solo hasta 50 → «-50». Sin etiquetas, sin división por peso.",
  "gen.pesosOficiales": "Usar los pesos del reglamento",
  "gen.pesosOficialesDesc":
    " — por género, en las edades {edades}. En las demás, o si compiten mixtos, se usan los que agregues aquí.",
  "gen.chipActiva": "Clic para desactivar",
  "gen.chipInactiva": "Desactivada — clic para activar",
  "gen.chipQuitar": "Quitar {etiqueta}",
  "gen.rangoAria": "Rango de cinturón a agregar",
  "gen.todosCubiertos": "Todos los grupos de cinturón ya están cubiertos.",
  "gen.agrupa": "Agrupa: {grupos}",
  "gen.desdeMayor": "«Desde» no puede ser mayor que «hasta».",
  "gen.seCruza": "«{nuevo}» se cruza con «{otro}».",
  "gen.desde": "desde",
  "gen.hasta": "hasta",
  "gen.a": "a",
  "gen.comp1": "1 competidor",
  "gen.compN": "{n} competidores",
  "gen.insuficiente": "insuficiente",
  "gen.llaveGenerada": "Llave ya generada ({estado})",

  // ── Llaves y grupos ──
  "llv.titulo": "Llaves y grupos —",
  "llv.desc":
    "Crea llaves de combate (eliminación) o grupos de figuras, asígnalos a un tatami —o déjalos en el pool para asignar después— y actívalos desde el panel del Juez Central. Cada llave muestra su estado: pendiente, activa o terminada.",
  "llv.estado.pendiente": "Pendiente",
  "llv.estado.activa": "Activa",
  "llv.estado.terminada": "Terminada",
  "llv.maxComp": "Máximo {n} competidores.",
  "llv.yaEnLista": "\"{nombre}\" ya está en la lista.",
  "llv.quitarComp.titulo": "Quitar competidor",
  "llv.quitarComp.mensaje": "¿Quitar a \"{nombre}\"{club} de la lista?",
  "llv.seleccionaCat": "Selecciona o escribe la categoría.",
  "llv.escribeNombre": "Escribe el nombre de la llave.",
  "llv.minFiguras": "Un grupo de figuras necesita mínimo {n} competidores.",
  "llv.minCombate":
    "Una llave de eliminación necesita mínimo 3 competidores. Con solo 2, haz un combate normal desde el tatami.",
  "llv.actualizada": "Llave actualizada.",
  "llv.grupoCreado": "Grupo de figuras creado.",
  "llv.creada": "Llave creada con sorteo aleatorio.",
  "llv.errorGuardar": "Error al guardar.",
  "llv.errorResultado": "No se pudo registrar el resultado.",
  "llv.pdfOk": "PDF de la llave descargado.",
  "llv.pdfError": "No se pudo generar el PDF de la llave.",
  "llv.eliminar.titulo": "Eliminar llave",
  "llv.eliminar.mensaje": "¿Eliminar \"{nombre}\"? Se perderá su contenido y resultados.",
  "llv.eliminada": "Llave eliminada.",
  "llv.errorEliminar": "No se pudo eliminar la llave.",
  "llv.filtroTipoAria": "Filtrar por tipo",
  "llv.todas": "Todas",
  "llv.filtroEstadoAria": "Filtrar por estado",
  "llv.todosEstados": "Todos los estados",
  "llv.pendientes": "Pendientes",
  "llv.activas": "Activas",
  "llv.terminadas": "Terminadas",
  "llv.filtroTatamiAria": "Filtrar por tatami",
  "llv.todosTatamis": "Todos los tatamis",
  "llv.sinAsignar": "Sin asignar (pool)",
  "llv.nueva": "+ Nueva",
  "llv.editarForm": "Editar",
  "llv.nuevoGrupo": "Nuevo grupo de figuras",
  "llv.editarGrupo": "Editar grupo de figuras",
  "llv.nuevaLlave": "Nueva llave de eliminación",
  "llv.editarLlave": "Editar llave de eliminación",
  "llv.tipoAria": "Tipo de llave",
  "llv.combateTab": "⚔️ Combate",
  "llv.figurasTab": "🥋 Figuras",
  "llv.otraCategoria": "Otra categoría…",
  "llv.nombrePh": "Nombre de la llave (ej: COMBATE JUVENIL -60KG)",
  "llv.categoriaPh": "Escribe la categoría (solo letras)",
  "llv.competidoresMin": "Competidores ({n}) · mínimo {min}",
  "llv.notaFiguras":
    "El grupo se encola y el Juez Central lo activa desde el tatami: carga todos los competidores de golpe y arma el podio al puntuar. Sin tatami queda en el pool para asignarlo después.",
  "llv.notaCombate":
    "El sistema sortea las posiciones y asigna los byes automáticamente. Editar competidores vuelve a sortear el cuadro. Sin tatami la llave queda en el pool.",
  "llv.crearGrupo": "Crear grupo ({n})",
  "llv.crearSortear": "Crear y sortear ({n})",
  "llv.vacio":
    "No hay llaves ni grupos creados. Crea uno con la lista de competidores; las de combate generan el cuadro con sorteo y los grupos de figuras se puntúan desde el tatami.",
  "llv.sinFiltros": "No hay llaves que coincidan con los filtros.",
  "llv.autoTitle": "Generada automáticamente desde las inscripciones",
  "llv.auto": "⚡ Auto",
  "llv.sinTatami": "Sin tatami",
  "llv.rondas": "ronda(s)",
  "llv.notaEditableFig": "Edita los competidores, la categoría o el tatami mientras esté pendiente.",
  "llv.notaNoEditableFig": "Grupo activo o terminado: no se edita para no afectar el podio.",
  "llv.notaMarcar":
    "Toca un competidor para marcarlo ganador; tócalo de nuevo para corregir. También avanza solo desde el tatami.",
  "llv.pdfFigTitle": "Lista de competidores para imprimir",
  "llv.pdfCombTitle": "Cuadro del sorteo para imprimir / publicar en cartelera",
  "llv.sinCompetidores": "Sin competidores.",
  "llv.podio": "🏆 Podio",

  // Combinar llaves / mover competidores (solo pendientes)
  "llv.seleccionarCombinar": "Seleccionar \"{nombre}\" para combinar",
  "llv.combinarBtn": "⧉ Combinar ({n})",
  "llv.combinar.titulo": "Combinar llaves",
  "llv.combinar.mensaje":
    "¿Combinar {n} llaves en una sola? Los competidores se unirán bajo \"{nombre}\", el cuadro se sorteará de nuevo y las llaves originales se eliminarán.",
  "llv.combinar.confirmar": "COMBINAR",
  "llv.combinar.error": "No se pudieron combinar las llaves.",
  "llv.combinar.nota":
    "Marca 2 o más llaves pendientes del mismo tipo y combínalas en una sola (re-sorteo automático).",
  "llv.mover.label": "Mover a…",
  "llv.mover.titulo": "Mover competidor",
  "llv.mover.mensaje":
    "¿Mover a \"{nombre}\" de \"{origen}\" a \"{destino}\"? Ambos cuadros se sortearán de nuevo.{vacia}",
  "llv.mover.origenVacia": " La llave de origen quedará vacía y se eliminará.",
  "llv.mover.confirmar": "MOVER",
  "llv.mover.error": "No se pudo mover el competidor.",
  "llv.mover.competidores": "Competidores · mover a otra llave",

  // ── Árbol de eliminación ──
  "bt.final": "Final",
  "bt.semifinal": "Semifinal",
  "bt.cuartos": "Cuartos",
  "bt.octavos": "Octavos",
  "bt.ronda": "Ronda {n}",
  "bt.bye": "BYE (pase directo)",
  "bt.porDefinir": "Por definir",
  "bt.campeon": "Campeón",
  "bt.bronce": "🥉 3er puesto",
  "bt.enTurno": "En turno",
  "bt.marcarGanador": "Marcar como ganador",
  "podio.titulo": "Podio de la categoría",

  // ── Panel de llaves en el tatami ──
  "lp.titulo": "Combates de eliminación",
  "lp.mostrarPuntuacion": "Mostrar puntuación",
  "lp.mostrarArbol": "Mostrar árbol",
  "lp.titleMarcador": "La pantalla pública pasará a mostrar el marcador de puntos",
  "lp.titleArbol": "La pantalla pública pasará a mostrar el árbol de la llave",
  "lp.publicoVe": "El público ve {que}. Al iniciar el cronómetro cambia solo a la puntuación.",
  "lp.elArbol": "el árbol de la llave",
  "lp.elMarcador": "el marcador de puntos",
  "lp.rojo": "(Rojo)",
  "lp.azul": "(Azul)",
  "lp.avanzaAuto": "Al presionar \"Guardar + Nuevo\" el ganador avanza en la llave automáticamente.",
  "lp.soltar.titulo": "SOLTAR COMBATE",
  "lp.soltar.mensaje":
    "¿Liberar este combate de eliminación? El marcador quedará suelto y el combate seguirá pendiente en la llave.",
  "lp.soltarLabel": "Soltar",
  "lp.soltarBtn": "Soltar",
  "lp.campeonLabel": "🏆 Campeón:",
  "lp.pendientesN": "{n} combate(s) pendiente(s)",
  "lp.sigue": "Sigue ({ronda}):",
  "lp.activar.titulo": "ACTIVAR COMBATE DE ELIMINACIÓN",
  "lp.activar.mensaje":
    "{llave} · {ronda}: {c1} (Rojo) vs {c2} (Azul). Los nombres se cargarán en el marcador con el tiempo pausado.",
  "lp.activarLabel": "Activar",
  "lp.activarBtn": "Activar",
  "lp.enCola": "⏳ {n} llave(s) más en cola en este tatami — aparecerán al terminar la actual.",

  // ── Grupos de figuras en el tatami ──
  "gf.titulo": "Grupos de figuras en cola",
  "gf.enCurso": "En curso: {nombre}",
  "gf.alGuardar": "Al guardar la categoría (\"Nueva categoría\") este grupo queda terminado.",
  "gf.soltar.titulo": "SOLTAR GRUPO DE FIGURAS",
  "gf.soltar.mensaje":
    "¿Liberar \"{nombre}\"? Volverá a la cola como pendiente y podrás activarlo de nuevo. Las puntuaciones sin guardar se descartan.",
  "gf.competidoresN": "{n} competidor(es)",
  "gf.activar.titulo": "ACTIVAR GRUPO DE FIGURAS",
  "gf.activar.mensaje":
    "Se cargarán {n} competidor(es) de \"{nombre}\" en la categoría de figuras. El nombre y la descripción se mostrarán al público.",
  "gf.enCola": "⏳ {n} grupo(s) más en cola en este tatami.",

  // ── Reportes ──
  "rep.titulo": "Reportes —",
  "rep.subtitulo": "{n} registros guardados en este campeonato",
  "rep.general": "Reporte general del campeonato",
  "rep.generando": "Generando...",
  "rep.excelZip": "Excel (ZIP)",
  "rep.excelCompleto": "Excel completo",
  "rep.pdfZip": "PDF (ZIP)",
  "rep.pdfCompleto": "PDF completo",
  "rep.dividir": "Dividir por tatami (ZIP)",
  "rep.registros": "Registros",
  "rep.filtrarCat": "Filtrar por {nombre} (puntuación {tipo})",
  "rep.puntIndividualCorta": "individual",
  "rep.puntCombateCorta": "de combate",
  "rep.seleccionados": "Seleccionados",
  "rep.tatami": "Tatami",
  "rep.todosTatamis": "Todos los tatamis",
  "rep.puntuacion": "Puntuación",
  "rep.todas": "Todas",
  "rep.puntCombate": "Puntuación combate",
  "rep.puntIndividual": "Puntuación individual",
  "rep.categoria": "Categoría",
  "rep.todasCategorias": "Todas las categorías",
  "rep.desde": "Desde",
  "rep.hasta": "Hasta",
  "rep.limpiar": "Limpiar",
  "rep.nSeleccionados": "{n} registro(s) seleccionado(s)",
  "rep.descSelExcel": "Descargar selección (Excel)",
  "rep.descSelPdf": "Descargar selección (PDF)",
  "rep.limpiarSel": "Limpiar selección",
  "rep.cargandoRegistros": "Cargando registros...",
  "rep.sinRegistros": "No hay registros con los filtros actuales.",
  "rep.sinRegistrosNota": "Los resultados se guardan cuando el Juez Central presiona \"Guardar + Nuevo\"",
  "rep.selTodos": "Seleccionar todos los visibles",
  "rep.marcador": "Marcador",
  "rep.ganador": "Ganador",
  "rep.jueces": "Jueces",
  "rep.rondas": "Rondas",
  "rep.fecha": "Fecha",
  "rep.individual": "Individual",
  "rep.eliminacion": "Eliminación · {ronda}",
  "rep.nComp": "{n} comp.",
  "rep.rojo": "Rojo",
  "rep.azul": "Azul",
  "rep.verPodio": "▾ Ver podio ({n})",
  "rep.ocultarPodio": "▲ Ocultar podio",
  "rep.verPodioLlave": "🏆 Ver podio de la llave",
  "rep.completo": "Completo",
  "rep.incompleto": "Incompleto",
  "rep.desempateReev": "Desempate reevaluado",
  "rep.empate": "Empate",
  "rep.especial": "Especial",
  "rep.podioLlave": "Podio de la llave",
  "rep.errorGenerar": "No se pudo generar el reporte.",

  // ── Resultados públicos ──
  "res.titulo": "Resultados",
  "res.sub": "Resultados públicos · Acceso libre, sin cuenta",
  "res.cargando": "Cargando resultados...",
  "res.errorConexion": "No se pudo conectar con el servidor.",
  "res.sinCampeonatos": "No hay campeonatos con resultados en este momento.",
  "res.pasoCampeonato": "1. Campeonato",
  "res.selecciona": "Selecciona el campeonato",
  "res.nResultados": "{n} resultado(s)",
  "res.buscar": "🔎 Busca tu nombre entre los competidores...",
  "res.buscarNota": "Escribe tu nombre para encontrar tus categorías al instante.",
  "res.filtroModalidad": "Modalidad",
  "res.modTodas": "Todas",
  "res.modCombate": "Combate",
  "res.modFiguras": "Figuras",
  "res.filtroCategoria": "Categoría",
  "res.todasCategorias": "Todas las categorías",
  "res.filtroTatami": "Tatami",
  "res.todosTatamis": "Todos los tatamis",
  "res.limpiar": "Limpiar filtros",
  "res.deTotal": "{n} de {total} resultados",
  "res.sinResultados": "Todavía no hay resultados en este campeonato.",
  "res.aLas": "Resultados a las {hora}",
  "res.aLas.envivo": "Se actualizan solos cada pocos minutos mientras dura el evento.",
  "res.publicados": "Publicados el {fecha}",
  "res.sinCoincidencias": "Ningún resultado coincide con tu búsqueda.",
  "res.podio": "🏆 Podio",
  "res.ranking": "Ranking",
  "res.ganador": "Ganador",
  "res.empate": "Empate",
  "res.rondas": "Puntos por ronda: {puntos}",
  "res.especial": "Especial",
  "res.competidores": "{n} competidores",
  "res.tatami": "Tatami {n}",
  "res.volverInicio": "← Inicio",
  "res.verResultados": "🏆 Ver resultados",

  // ── Rol maestro / gestión de usuarios ──
  "rol.maestro": "Maestro",
  "admin.usuarios.filtro.maestros": "Maestros",
  "admin.usuarios.club": "Club",
  "admin.usuarios.clubPh": "Nombre del club del maestro",
  "admin.usuarios.clubReq": "El club es obligatorio para un maestro.",
  "admin.usuarios.puedeJuzgar": "También puede juzgar (asignable a un tatami)",
  "admin.usuarios.rolMaestroNota": "El maestro inscribe a sus alumnos con el club que le asignes; el admin acepta o rechaza.",
  "admin.usuarios.delegacionPh": "Delegación del maestro (ciudad)",

  // ── Campos y estado del campeonato ──
  "camp.campos.fechaInicio": "Fecha de inicio",
  "camp.campos.fechaFin": "Fecha de fin",
  "camp.campos.lugar": "Sede / lugar",
  "camp.campos.ciudad": "Ciudad",
  "camp.campos.pais": "País",
  "camp.campos.estado": "Estado",
  "camp.campos.reglamento": "Reglamento",
  "camp.campos.reglamentoAyuda":
    "Todo el campeonato se puntúa con él. No se puede cambiar después de crearlo.",
  "camp.campos.artes": "Artes que acepta",
  "camp.campos.artesAyuda":
    "Todos compiten con el mismo reglamento. A quien viene de otra arte se le elige el grupo al inscribirlo.",
  "camp.artes.open": "Cualquiera (open)",
  "camp.campos.modalidades": "Modalidades",
  "camp.campos.modalidadesAyuda": "Las que se disputan. Se pueden cambiar después en «Generar llaves».",
  "geo.selecciona": "— Selecciona —",
  "geo.paisPrimero": "Elige primero un país",
  "geo.otraCiudad": "Otra ciudad…",
  "geo.ciudadLibre": "Escribe la ciudad",

  // ── Selector de fecha propio (<CampoFecha>) ──
  "fecha.elegir": "Elegir fecha",
  "fecha.hoy": "Hoy",
  "fecha.borrar": "Borrar",
  "fecha.mesAnterior": "Mes anterior",
  "fecha.mesSiguiente": "Mes siguiente",
  "fecha.cambiarVista": "Cambiar a años o meses",
  "camp.estado.preparacion": "En preparación",
  "camp.estado.en_curso": "En curso",
  "camp.estado.finalizado": "Finalizado",
  "camp.estado.preparacionAyuda": "En preparación los maestros pueden enviar inscripciones para tu revisión.",

  // ── Solicitudes de inscripción (moderación del admin) ──
  "camp.solicitudes.titulo": "Solicitudes de inscripción",
  "camp.solicitudes.pendientes": "{n} pendiente(s)",
  "camp.solicitudes.vacio": "No hay solicitudes pendientes.",
  "camp.solicitudes.solicitadoPor": "Solicitado por {nombre}",
  "camp.solicitudes.aceptar": "Aceptar",
  "camp.solicitudes.rechazar": "Rechazar",
  "camp.solicitudes.motivoPh": "Motivo del rechazo (opcional)",
  "camp.solicitudes.aceptada": "Inscripción aceptada",
  "camp.solicitudes.rechazada": "Inscripción rechazada",
  "camp.solicitudes.error": "No se pudo actualizar la solicitud",

  // ── Estado de una inscripción ──
  "insc.estado.pendiente": "Pendiente",
  "insc.estado.aceptada": "Aceptada",
  "insc.estado.rechazada": "Rechazada",
  "insc.motivo": "Motivo",

  // ── Selector (combobox) de club ──
  "form.clubSelecc": "Selecciona o escribe un club",
  "form.clubIndependiente": "Independiente",
  "form.clubOtro": "Otro…",
  "form.clubOtroPh": "Escribe el nombre del club",
  "form.clubFijo": "Club asignado por tu maestro",
  // ── Clubes del maestro (puede dirigir varios dojangs) ──
  "form.clubes": "Clubes / dojangs",
  "form.clubesAyuda": "Agrega uno o varios",
  "form.clubesPrincipalAyuda": "El primero es el principal",
  "form.clubesPrincipal": "Principal",
  "form.clubesHacerPrincipal": "Hacer principal",
  "form.clubesQuitar": "Quitar {club}",
  "form.clubesAgregar": "Agregar",
  "form.clubesOtroPh": "Agregar otro club",
  "form.clubesElegirPh": "Elige uno existente o escribe uno nuevo",
  "form.clubesExistentes": "Clubes ya registrados",
  "form.clubesNota": "Elige el club de la lista para que sea el mismo que ya existe; escríbelo solo si es nuevo.",
  "form.clubesRepetido": "{club} ya está en la lista.",
  "form.clubesTope": "Máximo {n} clubes por maestro.",
  "form.clubElegir": "Club del alumno",
  "form.clubElegirAyuda": "Elige a cuál de tus dojangs pertenece",
  "form.clubSinResultados": "Sin coincidencias — elige «Otro…» para escribirlo",
  "form.delegacion": "Delegación (ciudad)",
  "form.delegacionPh": "Ciudad de origen",
  "form.delegacionOtra": "Otra delegación…",
  "form.paisAuto": "País: {pais} (detectado automáticamente)",
  // ── Selector de delegación (país + ciudad) ──
  "form.paisSelecc": "Escribe o elige un país",
  "form.paisSinResultados": "Ningún país coincide",
  "form.delegacionCiudadSelecc": "Escribe o elige una ciudad",
  "form.delegacionPaisPrimero": "Elige primero un país",
  "form.ciudadSinResultados": "Sin coincidencias — elige «Otra ciudad…» para escribirla",

  // ── Panel del maestro ──
  "maestro.panel": "Panel del maestro",
  "maestro.tuClub": "Tu club",
  "maestro.tusClubes": "Tus clubes",
  "maestro.sinClub": "Tu administrador aún no te asignó un club. Pídele que lo configure.",
  "maestro.campeonatos": "Campeonatos",
  "maestro.sinCampeonatos": "No hay campeonatos disponibles en este momento. Cuando un administrador invite a tu club, sus campeonatos aparecerán aquí.",
  "maestro.inscribirAlumno": "Inscribir alumno",
  "maestro.enviarSolicitud": "Enviar solicitud",
  "maestro.enviando": "Enviando…",
  "maestro.cerrado": "Inscripciones cerradas",
  "maestro.noPreparacion": "Solo puedes inscribir cuando el campeonato está en preparación.",
  "maestro.solicitudEnviada": "Solicitud enviada. El administrador la revisará.",
  "maestro.errorEnviar": "No se pudo enviar la solicitud",
  "maestro.misSolicitudes": "Mis solicitudes",
  "maestro.sinSolicitudes": "Aún no has enviado solicitudes a este campeonato.",
  "maestro.misTatamis": "Mis tatamis (juez)",
  "maestro.cargando": "Cargando…",
  "maestro.tuDelegacion": "Delegación",
  "maestro.sinDelegacion": "Tu administrador aún no te asignó una delegación.",
  "maestro.reenviar": "Corregir y re-enviar",
  "maestro.reenviando": "Re-enviando…",
  "maestro.reenvioOk": "Solicitud re-enviada. El administrador la revisará.",
  "maestro.noEditar": "Esta solicitud ya fue enviada y no puede modificarse.",

  // ── Elegir al alumno en vez de teclearlo (F5-bis) ─────────────────
  // El nombre, la fecha, el género y el cinturón no cambian nunca; el peso sí.
  // Por eso la ficha se reutiliza y lo único que se escribe es el peso.
  "maestro.tusAlumnos": "Tus alumnos",
  "maestro.cargandoAlumnos": "Buscando tus alumnos…",
  "maestro.buscarAlumno": "Buscar por nombre o documento…",
  "maestro.sinCoincidencias": "Ningún alumno tuyo coincide con eso.",
  "maestro.sinAlumnos": "Todavía no tienes alumnos fichados. El primero se registra aquí abajo, y a partir del próximo campeonato solo hay que elegirlo.",
  "maestro.primeraVez": "Compite por primera vez",
  "maestro.fichaDeSiempre": "Su ficha de siempre",
  "maestro.elegirOtro": "Elegir otro",
  "maestro.yaInscrito": "Ya inscrito",
  "maestro.deTuClub": "De tu club en DINAMYT",
  "maestro.cuentaDinamyt": "Con su cuenta de DINAMYT",
  "maestro.datosDeDinamyt": "Nombre, fecha y género vienen de su cuenta. Pon el cinturón y el peso de este campeonato.",
  "maestro.sinAccesoMembresias": "Sin acceso en Membresías",
  "maestro.miembrosSinCuenta": "Entra con tu cuenta de DINAMYT para elegir a la gente de tu club sin teclearla.",
  "maestro.miembrosSinDinamyt": "No se pudo traer la gente de tu club desde DINAMYT. Puedes inscribir tecleando los datos.",
  "maestro.soloElPeso": "Sus datos ya vienen de la ficha. Escribe el peso de ESTE campeonato —es lo único que cambia— y corrige lo que haga falta.",

  // ── Apartado público de campeonatos ──
  "menu.campeonatos": "Campeonatos",
  "pub.camp.titulo": "Campeonatos",
  "pub.camp.sub": "Información pública · Inscripciones a través de tu maestro",
  "pub.camp.cargando": "Cargando campeonatos…",
  "pub.camp.errorConexion": "No se pudo conectar con el servidor.",
  "pub.camp.sinCampeonatos": "No hay campeonatos publicados en este momento.",
  "pub.camp.contactaMaestro": "📩 Contacta con tu maestro para inscribirte.",
  "pub.camp.fecha": "Fecha",
  "pub.camp.lugar": "Sede",
  "pub.camp.ciudad": "Ciudad",
  "pub.camp.pais": "País",
  "pub.camp.inscritos": "Inscritos",
  "pub.camp.jueces": "Jueces",
  "pub.camp.sinInscritos": "Todavía no hay inscritos aceptados.",
  "pub.camp.sinJueces": "Aún no hay jueces asignados.",
  "pub.camp.buscar": "Buscar por nombre o club…",
  "pub.camp.todosClubes": "Todos los clubes",
  "pub.camp.todasModalidades": "Todas las modalidades",
  "pub.camp.volver": "← Inicio",
  "pub.camp.boton": "🥋 Ver campeonatos",

  // ── Ficha completa de un campeonato (/campeonatos/:id) ──
  "pub.camp.abrir": "Ver campeonato",
  "pub.camp.volverLista": "← Campeonatos",
  "pub.camp.cargandoFicha": "Cargando el campeonato…",
  "pub.camp.noEncontrado": "No encontramos este campeonato. Puede que ya no esté publicado.",
  "pub.camp.tab.info": "Información",
  "pub.camp.clubes": "Clubes",
  "pub.camp.tatamis": "Tatamis",
  "pub.camp.datosEvento": "Datos del evento",
  "pub.camp.estado": "Estado",
  "pub.camp.fechaPorConfirmar": "Fecha por confirmar",
  "pub.camp.sinDato": "Sin definir",
  "pub.camp.modalidades": "Modalidades",
  "pub.camp.clubesAsistentes": "Clubes asistentes",
  "pub.camp.unCompetidor": "1 competidor",
  "pub.camp.nCompetidores": "{n} competidores",
  "pub.camp.sinTatamis": "Aún no hay tatamis configurados.",
  "pub.camp.tatamiInactivo": "Desactivado",
  "pub.camp.verPantallaTatami": "📺 Ver pantalla",
  "pub.camp.filtrosAbrir": "▼ Filtros y búsqueda",
  "pub.camp.filtrosCerrar": "▲ Ocultar filtros",
  "pub.camp.mostrando": "Mostrando {n} de {total}",
  "pub.camp.sinCoincidencias": "Nadie coincide con el filtro.",
  "pub.camp.sinTatami": "Sin tatami asignado",
  "pub.camp.sinClub": "Sin club",
  "pub.camp.sinModalidades": "Sin modalidades",

  // ── El panel local de contingencia (`/local`) ────────────────────────────
  //
  // Esta pantalla entera estaba escrita a mano en español: era la única de
  // Campeonatos que no pasaba por aquí. Y es justo la que se abre cuando se cae
  // la red del evento, o sea el peor momento para no entender un botón.
  //
  // Lo que NO se traduce y no es descuido: `HONG` y `CHUNG` son los nombres de
  // las esquinas en el tatami —como «rojo» y «azul» no lo son—, y `J1`…`J4` son
  // los puestos de la mesa. Se dicen igual en las dos lenguas y en el tatami.
  "local.volver": "← Volver",
  "local.panel": "Panel local",
  "local.avisoTitulo": "🛟 PANEL LOCAL DE CONTINGENCIA — SIN SERVIDOR",
  "local.avisoTexto":
    "Todo se guarda solo en este dispositivo (sobrevive recargas) con la hora de cada anotación. Cuando el sistema en red vuelva, dicta el registro a la mesa de control o reingresa los puntos por el flujo normal.",
  "local.modo": "Modo:",
  "local.soy": "Soy:",
  "local.porJuez":
    "Cada juez ({roles}) tiene su propio registro en este dispositivo, separado por modo.",
  "local.misPuntos": "Mis puntos",
  "local.sinAnotaciones":
    "Aún no hay anotaciones. Cada punto que marques queda guardado aquí con su hora.",
  "local.registro": "Registro local ({n})",
  "local.deshacer": "↩ Deshacer último",
  "local.borrar": "Borrar registro",
  "local.borrarConfirmar": "✓ Sí, borrar todo",
  "local.anotarNota": "Anotar nota local",
  "local.nombrePh": "Nombre del competidor",
  "local.notaPh": "Nota (ej: 8.50)",
  "local.guardarNota": "Guardar nota",

  // ── Errores que se le enseñan a una persona ──────────────────────────────
  //
  // Estaban escritos a mano en su `throw`, así que salían en español aunque la
  // pantalla estuviera en inglés. Son los tres del generador de reportes, el de
  // importar resultados y el del socket.
  "err.reporteNoArchivo": "El servidor no devolvió un archivo de reporte válido.",
  "err.reporteVacio": "El reporte se generó vacío. Intenta de nuevo.",
  "err.resultadosVacio": "El archivo de resultados salió vacío.",
  "err.importarResultados":
    "No se pudo importar el archivo. ¿Es un export de resultados de DINAMYT?",
  "err.accionRechazada": "Acción rechazada",
  "err.quitarSnapshot": "No se pudo quitar el snapshot.",

  // ── Importar resultados (la pantalla del ONLINE) ─────────────────────────
  //
  // Era una de las cuatro pantallas de Campeonatos que no pasaban por aquí, y
  // la usa quien publica los resultados el lunes después del campeonato.
  "imp.titulo": "Importar resultados",
  "rep.publicarTitulo": "Publicar en línea",
  "rep.publicarAyuda": "Descarga un archivo .json con los resultados para importarlo en el sitio web (software de la red) y publicarlos.",
  "imp.sub":
    "Sube el archivo .json exportado desde el software local (Reportes → «Exportar resultados») para publicarlo en la página pública de resultados.",
  "imp.subir": "Subir archivo de resultados",
  "imp.archivoAria": "Archivo .json de resultados",
  "imp.importando": "Importando…",
  "imp.importar": "Importar y publicar",
  "imp.nResultados": "{n} resultado(s).",
  "imp.publicados": "Publicados actualmente",
  "imp.verPublica": "Ver página pública ↗",
  "imp.sinImportados": "Aún no hay resultados importados.",
  "imp.quitar": "Quitar",
  "imp.quitarConfirmar": "¿Quitar de la web pública los resultados de «{nombre}»?",
  "imp.quitado": "Se quitó «{nombre}» de los resultados públicos.",
  "comun.selecciona": "— Selecciona —",
  // El titular del bloque de descalificación del Juez Central. Los VALORES de
  // los motivos siguen viajando en español al servidor (ver `tatami/[id]`).
  "tat.jc.descalificacion": "Descalificación directa",

  // ── El panel del competidor (F3) ─────────────────────────────────────────
  "rol.competidor": "Competidor",
  "menu.miPanel": "Mi panel",
  "mi.titulo": "Mi panel",
  "mi.error": "No se pudo cargar tu panel.",
  "mi.reintentar": "Reintentar",
  "mi.irConsola": "Ir a mi consola",
  "mi.sinCuenta":
    "Tu usuario no viene de una cuenta de DINAMYT, así que no tiene ninguna ficha de atleta enlazada. Entra desde el portal para ver tu historial.",
  "mi.reclamar.titulo": "Encuentra tu ficha de atleta",
  "mi.reclamar.ayuda":
    "Si ya competiste —con tu club o por tu cuenta—, tu ficha existe. Escribe tu documento y tu fecha de nacimiento tal como los registraron, y la enlazamos con tu cuenta: tu historial aparece entero.",
  "mi.reclamar.documento": "Documento",
  "mi.reclamar.fecha": "Fecha de nacimiento",
  "mi.reclamar.boton": "Enlazar mi ficha",
  "mi.reclamar.buscando": "Buscando…",
  "mi.reclamar.ok": "Listo: tu ficha quedó enlazada con tu cuenta.",
  "mi.reclamar.error": "No se pudo enlazar la ficha.",
  "mi.reclamar.otra": "¿Compites también con otra ficha? Enlázala",
  "mi.ficha.titulo": "Tu ficha",
  "mi.fichas.titulo": "Tus fichas",
  "mi.maestro": "Tu maestro",
  "mi.stats.titulo": "Tus números",
  "mi.stats.combates": "Combates",
  "mi.stats.victorias": "Victorias",
  "mi.stats.derrotas": "Derrotas",
  "mi.stats.oro": "Oro",
  "mi.stats.plata": "Plata",
  "mi.stats.bronce": "Bronce",
  "mi.stats.porAnio": "Medallas por año",
  "mi.stats.porModalidad": "Medallas por modalidad",
  "mi.stats.sinConfirmar":
    "{n} de estos datos salen de llaves sin enlace y se buscaron por tu nombre: puede que alguno no sea tuyo.",
  "mi.tipo.combate": "Combate",
  "mi.tipo.figuras": "Figuras",
  "mi.proximos.titulo": "Tus próximos campeonatos",
  "mi.proximos.vacio": "No tienes campeonatos por delante.",
  "mi.insc.titulo": "Tus inscripciones",
  "mi.insc.vacio": "Todavía no tienes inscripciones.",
  "mi.insc.aceptada": "Aceptada",
  "mi.insc.pendiente": "Pendiente de revisión",
  "mi.insc.rechazada": "Rechazada",
  "mi.insc.motivo": "Motivo:",
  "mi.insc.porMaestro": "Te inscribió {nombre}",
  "mi.res.titulo": "Tus resultados",
  "mi.res.vacio": "Aún no hay resultados tuyos.",
  "mi.res.puesto": "{n}.º puesto",
  "mi.res.sinConfirmar": "Sin confirmar",
  "mi.res.sinConfirmarTitle": "Encontrado por tu nombre en una llave que no está enlazada a tu ficha.",
  "mi.sinFecha": "Fecha por confirmar",
  "admin.usuarios.filtro.competidores": "Competidores",
  "admin.usuarios.masCompetidores": "+{n} competidores",
  "admin.usuarios.masCompetidoresTitle":
    "Quienes solo compiten entran a su panel, no a la consola. No salen en la lista para no tapar al personal; el buscador sí los encuentra.",
  "comp.cuenta.enlazada": "Con cuenta",
  "comp.cuenta.enlazadaTitle": "Esta ficha es de una cuenta de DINAMYT: sus resultados salen en el panel de esa persona.",
  "comp.cuenta.enlazar": "Enlazar cuenta",
  "comp.cuenta.desenlazar": "Desenlazar",
  "comp.cuenta.correo": "Correo de su cuenta de DINAMYT",
  "comp.cuenta.ayuda":
    "La persona tiene que haber entrado una vez a Campeonatos desde el portal. Después verá esta ficha y sus resultados en su panel.",
  "comp.cuenta.confirmarTitulo": "Desenlazar la cuenta",
  "comp.cuenta.confirmarMensaje":
    "La ficha de {nombre} dejará de verse en el panel de esa persona. Sus inscripciones y resultados no se tocan.",
  "comp.cuenta.error": "No se pudo cambiar el enlace de la ficha.",
} as const;

export type ClaveTexto = keyof typeof es;

// ─── English ─────────────────────────────────────────────────────────────────
const en: Record<ClaveTexto, string> = {
  "menu.etiqueta": "Menu",
  "menu.navegacion": "Go to",
  "app.antetitulo": "DINAMYT · Championships",
  "app.nombreCorto": "Championships",
  "menu.abrir": "Open menu",
  "menu.cerrar": "Close menu",
  "menu.inicio": "Home",
  "menu.pantallaPublica": "Public display",
  "menu.modoClaro": "Light mode",
  "menu.modoOscuro": "Dark mode",
  "menu.idioma": "Language",
  "menu.sesion": "Session",
  "menu.ecosistema": "Go to DINAMYT",
  "menu.ecosistemaTitulo": "Your account, your club and all your apps",
  "pub.controles": "Theme & language",
  "rol.admin": "Administrator",
  "rol.superadmin": "Superadmin",
  "rol.juez": "Judge",

  "logout.boton": "Sign out",
  "logout.cerrando": "Logging out...",

  "login.eyebrow": "DINAMYT",
  "login.titulo": "Sign in to",
  "login.tituloAcento": "Championships",
  "login.subtitulo": "Sign in with your account to score or manage the championship.",
  "login.volverAlPortal": "Go to the DINAMYT portal",
  "login.entrandoDinamyt": "Signing you in from DINAMYT…",
  "login.publica.intro": "Here to watch? No account needed.",
  "login.publica.boton": "Choose tatami",
  "login.o": "or",
  "login.correo": "Email",
  "login.contrasena": "Password",
  "login.entrar": "Sign in",
  "login.verificando": "Verifying…",
  "login.errorConexion": "Could not connect to the server",
  "login.olvidada": "Forgot your password?",
  "login.sso": "Sign in with the DINAMYT portal",
  "login.ssoSoloEnEstePc": "You can't sign in with DINAMYT from another device: the session only returns to the event PC itself. Open it on that PC as http://localhost:3000, or sign in here with this installation's username and password.",
  "login.sinCuenta": "No account yet?",
  "login.registrate": "Sign up at DINAMYT",
  "login.sesionCerrada": "You have been signed out.",
  "login.sesionCerradaDinamyt": "You have been signed out of Championships and DINAMYT.",
  "pie.privacidad": "Privacy",
  "pie.ayuda": "Need help?",
  "pie.derechos": "All rights reserved.",
  "pie.nota": "DINAMYT Championships is a work protected by copyright.",
  "pie.ia": "Built with the help of artificial intelligence.",

  "juez.bienvenido": "Welcome,",
  "juez.misTatamis": "My Assigned Tatamis",
  "juez.instruccion": "Tap your tatami to enter with the role the administrator assigned you.",
  "juez.entrar": "Enter →",
  "juez.tatami": "Tatami",
  "juez.cargando": "Loading your assignments...",
  "juez.sinAsignacion": "You don't have a tatami assigned yet.",
  "juez.sinAsignacionDesc":
    "Ask the championship administrator to assign you to a tatami with your judge role. Once done, it will appear here — reload the page or sign in again.",
  "juez.offline":
    "📴 Offline — showing your saved tatamis. Tap yours to return to your local scoring screen.",
  "rol.arbitro": "Center Judge",
  "rol.j1": "Corner Judge 1",
  "rol.j2": "Corner Judge 2",
  "rol.j3": "Corner Judge 3",
  "rol.j4": "Corner Judge 4",

  "pantalla.sub": "Public Display · Free access, no account",
  "pantalla.cargando": "Loading championships...",
  "pantalla.errorConexion": "Could not connect to the server.",
  "pantalla.sinCampeonatos": "There are no active championships right now.",
  "pantalla.pasoCampeonato": "1. Championship",
  "pantalla.selecciona": "Select the championship",
  "pantalla.pasoTatami": "2. Tatami",
  "pantalla.sinTatamis": "This championship has no active tatamis.",
  "pantalla.tatami": "Tatami",
  "pantalla.loginJuez": "Sign in as judge",

  "acceso.incompleto": "The QR code is incomplete. Ask the administrator to generate a new one.",
  "acceso.invalido":
    "The QR code expired or is not valid. Ask the administrator to generate a new one, or sign in with your username and password.",
  "acceso.irLogin": "Go to sign in",
  "acceso.entrando": "Entering your tatami…",

  "comun.cargando": "Loading…",
  "comun.crear": "Create",
  "comun.cancelar": "Cancel",
  "comun.editar": "Edit",
  "comun.cerrar": "Close",
  "comun.guardar": "Save",
  "comun.guardarCambios": "Save changes",
  "comun.eliminar": "Delete",
  "comun.quitar": "Remove",
  "comun.volver": "← Back",
  "comun.activo": "Active",
  "comun.inactivo": "Inactive",
  "comun.activar": "Activate",
  "comun.desactivar": "Deactivate",
  "comun.reactivar": "Reactivate",
  "comun.por": "by",
  "comun.tatamis": "tatamis",
  "comun.jueces": "judges",

  "campo.verContrasena": "Show password",
  "campo.ocultarContrasena": "Hide password",

  "e404.codigo": "404",
  "e404.titulo": "This screen does not exist",
  "e404.desc":
    "The address you opened does not match any DINAMYT screen. The link may be mistyped, or the page may have moved.",
  "e404.ruta": "Address you requested",
  "e404.inicio": "Go to home",
  "e404.volver": "← Go back",
  "e404.pantalla": "📺 Public display",

  "mant.titulo": "We are updating DINAMYT",
  "mant.desc":
    "The system is under maintenance for a few minutes. Your data is saved; come back in when it is done.",
  "mant.reintentar": "Try again",
  "mant.comprobando": "Checking...",
  "mant.aviso": "Leave this screen open: it comes back on its own when we finish.",
  "mant.panel": "Maintenance mode",
  "mant.panelDesc":
    "Closes the application for everyone but you (the superadmin). Turn it on before uploading an update: whoever is connected sees a notice instead of being cut off mid-task.",
  "mant.estadoActivo": "On — only you can get in",
  "mant.estadoInactivo": "Off — the application is open",
  "mant.activar": "Turn on maintenance",
  "mant.desactivar": "Turn off maintenance",
  "mant.mensajeLabel": "Notice users will see (optional)",
  "mant.activadoOk": "Maintenance mode is on.",
  "mant.desactivadoOk": "Maintenance mode is off.",
  "mant.error": "Could not change maintenance mode.",
  "mant.desde": "On since",
  "mant.confActivar.titulo": "Turn on maintenance mode?",
  "mant.confActivar.mensaje":
    "Judges, masters and public displays will not be able to use the application until you turn it off. You will keep working as usual.",

  "org.etiqueta": "Organization",
  "org.todas": "All (super administrator)",
  "org.noConsta": "Unknown: it will show up next time you sign in from DINAMYT",
  "org.sinNombre": "Unnamed organization",
  "org.informe.titulo": "Administrators per organization",
  "org.informe.ayuda":
    "The rule is one administrator per organization. It already applies to anyone signing in for the first time; nobody who was already here is touched. These organizations have more than one: decide in each who keeps the console.",
  "org.informe.admins": "{n} administrators",
  "org.informe.sinOrg": "{n} administrator(s) with no organization yet (known once they sign in from DINAMYT):",
  "org.informe.conUno": "{n} organization(s) with a single administrator.",
  "org.traspaso.pasar": "Move everything from",
  "org.traspaso.a": "to",
  "org.traspaso.ver": "Preview",
  "org.traspaso.seMueven": "Moves:",
  "org.traspaso.nada": "nothing (that workspace is empty)",
  "org.traspaso.choques": "Not yet: {n} record(s) share a document number in both. Fix them first:",
  "org.traspaso.aplicar": "Transfer",
  "org.traspaso.confirmarTitulo": "Transfer the workspace?",
  "org.traspaso.confirmar": "Everything from {de} —championships, records, brackets, results and their people— becomes {a}'s. It cannot be undone from here.",
  "org.traspaso.hecho": "Done: everything now belongs to {a}. You can deactivate the other administrator from the user list.",
  "org.traspaso.error": "The transfer could not be done.",

  "admin.panel": "Administration Panel",
  "admin.tab.campeonatos": "Championships",
  "admin.tab.jueces": "Judges / Users",
  "admin.tab.competidores": "Competitors",
  "admin.camp.nuevo": "+ New Championship",
  "admin.camp.buscar": "Search championship by name...",
  "admin.camp.filtroAria": "Filter championships by status",
  "admin.filtro.todos": "All",
  "admin.filtro.activos": "Active",
  "admin.filtro.inactivos": "Inactive",
  "admin.camp.crear.titulo": "Create Championship",
  "admin.camp.nombre": "Championship name",
  "admin.camp.desc": "Description (optional)",
  "admin.camp.tatamisLabel": "Tatamis:",
  "admin.camp.max10": "maximum 10",
  "admin.camp.creando": "Creating…",
  "admin.camp.vacio": "No championships created yet. Create one to get started.",
  "admin.camp.sinCoincidencias": "No championship matches the filters.",
  "admin.camp.oculto": " · hidden from the public",
  "admin.camp.verDetalles": "View details →",
  "admin.camp.desactivadoMsg": "\"{nombre}\" deactivated: the public can no longer see it.",
  "admin.camp.activadoMsg": "\"{nombre}\" activated: visible to the public.",
  "admin.camp.errorEstado": "Could not change the championship status",
  "admin.camp.creado": "Championship created successfully",
  "admin.camp.errorCrear":
    "Could not create the championship. If the server was asleep it may take ~1 min to wake up: check the list before retrying.",
  "admin.usuarios.titulo": "Users",
  "admin.usuarios.nuevo": "+ Create User",
  "admin.usuarios.crear.titulo": "Create User",
  "admin.usuarios.nombre": "Full name",
  "admin.usuarios.correo": "Email",
  "admin.usuarios.contrasena": "Password",
  "admin.usuarios.soloJueces":
    "The new user will be created as a judge on your team. Only the super administrator can create administrators.",
  "admin.usuarios.buscar": "Search by name or email...",
  "admin.usuarios.filtroAria": "Filter by user type",
  "admin.usuarios.filtro.todos": "All types",
  "admin.usuarios.filtro.admins": "Administrators",
  "admin.usuarios.filtro.jueces": "Judges",
  "admin.usuarios.mostrarInactivos": "Show inactive",
  "admin.usuarios.agregado": "Added",
  "admin.usuarios.editarA": "Edit {nombre}",
  "admin.usuarios.nuevaContrasena": "New password (leave empty to keep current)",
  "admin.usuarios.rolLabel": "Role:",
  "admin.usuarios.notaReset":
    "If the judge forgot their password, type a new one here and share it with them: only an administrator can do this reset.",
  "admin.usuarios.notaPropio": " You cannot change your own role.",
  "admin.usuarios.notaRolCambio": " Turning a judge into an administrator releases their tatami assignments.",
  "admin.usuarios.actualizado": "User updated successfully",
  "admin.usuarios.errorActualizar": "Could not update the user",
  "admin.usuarios.creado": "User created successfully",
  "admin.usuarios.altaDinamytNota": "The account is created in DINAMYT, inside your organization, and the judge sets their password with the invitation link. Masters sign in with their own account from their club: invite their club to the championship.",
  "admin.usuarios.altaCorreo": "Judge added. DINAMYT sent them an email to set their password.",
  "admin.usuarios.altaExistente": "Judge added. They already had a DINAMYT account: they sign in with it.",
  "admin.usuarios.altaEnlace": "Judge added. The email was not sent: send them this link (by WhatsApp, for example) so they can set their password.",
  "admin.usuarios.enlaceTitulo": "Invitation link · expires in {dias} days",
  "admin.usuarios.copiar": "Copy link",
  "admin.usuarios.copiado": "Link copied",
  "admin.usuarios.contrasenaEnDinamyt": "This is a DINAMYT account: its password is changed in DINAMYT.",
  "admin.usuarios.errorCrear": "Could not create the user",
  "admin.usuarios.noPropio": "You cannot deactivate your own user",
  "admin.usuarios.desactivado": "User deactivated",
  "admin.usuarios.reactivado": "User reactivated",
  "admin.usuarios.errorEstado": "Could not change the user status",
  "admin.usuarios.confDesactivar.titulo": "Deactivate user",
  "admin.usuarios.confDesactivar.mensaje":
    "Deactivate {nombre}? They will not be able to sign in and their tatami assignments will be removed.",

  "camp.activoPublico": "Active (visible to the public)",
  "camp.inactivoPublico": "Inactive (hidden from the public)",
  "camp.reportes": "Reports",
  "camp.llaves": "Brackets",
  "camp.generarLlaves": "⚡ Generate brackets",
  "camp.editar.titulo": "Edit Championship",
  "camp.actualizado": "Championship updated",
  "camp.errorActualizar": "Could not update the championship",
  "camp.eliminar.titulo": "Delete championship",
  "camp.eliminar.mensaje":
    "Delete the championship \"{nombre}\"? Its tatamis, assignments and brackets will be deleted. This action cannot be undone.",
  "camp.errorEliminar": "Could not delete the championship",
  "camp.desactivadoMsg": "Championship deactivated: the public can no longer see it.",
  "camp.activadoMsg": "Championship activated: visible to the public.",
  "camp.tatamis.titulo": "Tatamis",
  "camp.tatamis.cantidad": "Number of tatamis",
  "camp.tatamis.aplicar": "Apply",
  "camp.tatamis.ayuda":
    "You can change how many tatamis the championship has while it is in preparation.",
  "camp.tatamis.bloqueado":
    "The number of tatamis can only be changed while the championship is in preparation.",
  "camp.tatamis.confirmar.titulo": "Reduce the number of tatamis",
  "camp.tatamis.confirmar.mensaje":
    "Tatamis {desde} to {hasta} will be deleted. Judges assigned to them will be freed. If any of them has brackets or bouts, it cannot be deleted.",
  "camp.tatamis.error": "Could not change the number of tatamis.",
  "camp.inscripciones.boton": "Enrollments",
  "camp.inscripciones.aviso": "{n} enrollment request(s) to review.",
  "camp.inscripciones.revisar": "Review →",
  "camp.tatami": "Tatami",
  "camp.asignaciones": "Assignments",
  "camp.asignado": "Assigned",
  "camp.sinJueces": "No judges assigned",
  "camp.seleccionaTatami": "Select a tatami to see its assignments",
  "camp.qr.boton": "📱 QR",
  "camp.qr.tooltip":
    "Direct-access QR: the judge scans it and enters their role without typing username or password",
  "camp.qr.titulo": "📱 Direct access for {nombre}",
  "camp.qr.rolLabel": "Role:",
  "camp.qr.desc":
    "The judge scans this code with their phone camera (connected to the event WiFi) and goes straight to their tatami, no username or password. Valid for 72 hours.",
  "camp.qr.alt": "Access QR for {nombre}",
  "camp.qr.copiar": "Copy link",
  "camp.qr.copiado": "Link copied to clipboard",
  "camp.qr.errorCopiar": "Could not copy the link",
  "camp.qr.error": "Could not generate the access QR",
  "camp.asignar.buscar": "Search judge by name or email",
  "camp.asignar.seleccionado": "Selected: {nombre} ({email})",
  "camp.asignar.sinResultados": "No judges available with that search.",
  "camp.asignar.boton": "Assign",
  "camp.asignar.abrir": "+ Assign Judge",
  "camp.asignar.completo":
    "All roles on this tatami are already assigned. Remove an assignment to free a role.",
  "camp.asignar.ok": "Judge assigned successfully",
  "camp.asignar.error": "Could not assign the judge",
  "camp.desasignar.ok": "Assignment removed",
  "camp.desasignar.error": "Could not remove the assignment",
  "camp.abrirJC": "Open as Center Judge",

  "alert.confirmar": "Confirm",
  "alert.entendido": "Got it",
  "alert.cerrar": "CLOSE",
  "alert.volver": "Back",
  "alert.esperandoCierre": "WAITING FOR CENTER JUDGE TO CLOSE",
  "alert.esperandoJC": "WAITING FOR THE CENTER JUDGE",
  "alert.descalificado": "DISQUALIFIED",
  "alert.superioridad": "TECHNICAL SUPERIORITY",
  "alert.lidera": "{lider} leads by {dif} points — The Center Judge is evaluating",
  "alert.terminara1": "The match will end and",
  "alert.terminara2": "will be the winner by technical superiority.",
  "alert.confirmarGanador": "✓ CONFIRM WINNER",
  "alert.reanudar": "▶ RESUME MATCH",
  "alert.ganadorBtn": "🏆 WINNER: {nombre}",

  "tat.tatamiMayus": "TATAMI",
  "tat.combate": "Combat",
  "tat.figuras": "Forms",
  "tat.cat": "CAT:",
  "tat.esquinas": "CORNERS",
  "tat.jcentral": "C. JUDGE",
  "tat.conexiones": "Connections:",
  "tat.conectado": "Connected",
  "tat.sinConexion": "Offline",
  "tat.sinConexionLista": "⚠ Offline: {roles}",
  "tat.deshacer": "↩ Undo",
  "tat.pendientes": "{n} pending",
  "tat.combateNumPant": "Match #{n}",
  "tat.combateNumTop": "MATCH #{n}",
  "tat.envivo": "Live",
  "tat.desconectado": "Disconnected",

  "tat.accionRechazada": "ACTION REJECTED",
  "tat.sesion.titulo": "SESSION OPEN ON ANOTHER DEVICE",
  "tat.sesion.mensaje":
    "Your {rol} role connected from another screen or device, so this one became inactive. If it's you, you can take back control here.",
  "tat.sesion.retomar": "⟳ RESUME HERE",
  "tat.rolNoDisponible": "Role not available",
  "tat.offline.titulo": "📴 NO CONNECTION TO THE SERVER",
  "tat.offline.mensaje":
    "Retrying automatically every few seconds. Check that the backend window is open and this device is still on the event network.",
  "tat.offline.reintentar": "⟳ Retry now",
  "tat.conectando": "Connecting to the tatami…",
  "tat.desactivadoPantalla": "THIS TATAMI IS CURRENTLY DEACTIVATED",
  "tat.desactivadoOverlay": "TATAMI DEACTIVATED",
  "tat.esperandoActivacion": "Waiting for the Center Judge to activate",
  "tat.activo": "ACTIVE",
  "tat.desactivado": "DEACTIVATED",
  "tat.desactivarTatami.titulo": "DEACTIVATE TATAMI",
  "tat.desactivarTatami.mensaje":
    "Are you sure? The public display will show 'Deactivated' and judges will not be able to score.",
  "tat.volver.titulo": "GO BACK",
  "tat.volver.mensaje": "Go back to the panel? Points are saved on the server and can be recovered.",
  "tat.figCurso.titulo": "FORMS IN PROGRESS",
  "tat.figCurso.mensaje": "Save or reset the forms category before switching to combat.",
  "tat.combCurso.titulo": "MATCH IN PROGRESS",
  "tat.combCurso.mensaje":
    "There is an active match with points or elapsed time. You must save or reset before changing the category.",
  "tat.offSelector": "📴 OFFLINE · What do you need to record?",
  "tat.offSelectorNota": "Here you jot down your points in a local notebook.",

  "tat.off.pendiente": "📋 Pending local record",
  "tat.off.sinConexion": "📴 Offline — local record active",
  "tat.off.registro": "📋 Local record ({n})",
  "tat.off.deshacerUltimo": "↩ Undo last",
  "tat.off.siBorrar": "✓ Yes, delete all",
  "tat.off.borrar": "Delete record",

  "tat.juez.noParticipa": "{rol} does not participate in this match",
  "tat.juez.noParticipaDesc":
    "The Center Judge set up the match with {n} corner judges. Your points would not count on the scoreboard.",
  "tat.juez.misPuntos": "My points",
  "tat.juez.offDesc":
    "Your points are being saved on this phone (they survive reloads). When the connection returns they are sent to the table automatically.",
  "tat.juez.reconectadoDesc":
    "Connection recovered: your record was already sent to the table. The Center Judge will apply or discard it and this notebook will clear itself.",
  "tat.flash.registroEnviado": "RECORD SENT TO THE TABLE",
  "tat.flash.mesaAplico": "THE TABLE APPLIED YOUR RECORD",
  "tat.flash.mesaDescarto": "THE TABLE DISCARDED YOUR RECORD",
  "tat.flash.nombresRequeridos": "NAMES REQUIRED",
  "tat.flash.combateFinalizado": "MATCH FINISHED",
  "tat.flash.nadaDeshacer": "NOTHING TO UNDO",
  "tat.flash.oroBloqueado": "GOLDEN POINT LOCKED",
  "tat.flash.tiempoAgotado": "TIME IS UP — PRESS RESET",
  "tat.flash.combateGuardado": "MATCH SAVED",
  "tat.oroEsperaJuez": "🏆 Golden point awaiting Center Judge approval",
  "tat.cerradoEsperaJuez": "🏆 Match finished — waiting for the Center Judge",

  "tat.jc.oroPorAprobar": "GOLDEN POINT TO APPROVE",
  "tat.jc.oroPara": "Point for",
  "tat.jc.elCompetidor": "the competitor",
  "tat.jc.oroNoSumado": "not added",
  "tat.jc.oroDesc1": ". It is still",
  "tat.jc.oroDesc2":
    " to the scoreboard: if you approve it, it is added, the winner is declared and the match ends; if you reject it, it is discarded and the match continues.",
  "tat.jc.aprobarFinalizar": "✓ APPROVE AND FINISH",
  "tat.jc.rechazarContinuar": "✕ REJECT AND CONTINUE",
  "tat.jc.offDesc":
    "Offline: your special points and penalties are saved on this device. Keep time manually; the full detail is at the bottom of this screen.",
  "tat.jc.reconectadoDesc":
    "Connection recovered. Reconcile the record at the bottom of this screen with the table (apply points/penalties with the normal buttons or declare the winner) and then delete it there.",
  "tat.jc.propuestas.titulo": "📥 Judges' local records — to resolve",
  "tat.jc.propuestas.desc":
    "These points were recorded offline. Applying them adds them to the CURRENT scoreboard with their detail in the log; discarding them leaves a record.",
  "tat.jc.propuestas.anotaciones": "entry(ies)",
  "tat.jc.aplicarReg.titulo": "APPLY LOCAL RECORD",
  "tat.jc.aplicarReg.mensaje":
    "{n} point(s) from {rol} will be added to the current scoreboard, with their detail in the log.",
  "tat.jc.aplicarReg.confirmar": "APPLY",
  "tat.jc.aplicarBtn": "✓ Apply to scoreboard",
  "tat.jc.descartarReg.titulo": "DISCARD LOCAL RECORD",
  "tat.jc.descartarReg.mensaje":
    "The record from {rol} will be discarded without adding points (a note will remain in the log).",
  "tat.jc.descartarReg.confirmar": "DISCARD",
  "tat.jc.descartarBtn": "Discard",
  "tat.jc.cerradoBanner1": "🏆 Match finished — Winner:",
  "tat.jc.cerradoBanner2": "Save with SAVE + NEW or discard with FULL RESET.",
  "tat.jc.nombreHong": "Hong Name (Required)",
  "tat.jc.nombreChung": "Chung Name (Required)",
  "tat.jc.ingresaNombres": "⚠️ Enter the names before starting the timer",
  "tat.jc.pausa": "PAUSE",
  "tat.jc.iniciar": "START",
  "tat.jc.reiniciarCrono": "RESET",
  "tat.jc.nombresReq.titulo": "NAMES REQUIRED",
  "tat.jc.nombresReq.crono":
    "You must enter both competitors' names before starting the timer. The name appears on the public display and in the reports.",
  "tat.jc.nombresReq.ganador": "You must enter both competitors' names before declaring a winner.",
  "tat.jc.nombresReq.dq": "You must enter both competitors' names before disqualifying.",
  "tat.jc.config": "Match settings",
  "tat.jc.jueces": "Judges:",
  "tat.jc.puntosJC": "Center Judge points",
  "tat.jc.faltas": "Penalties",
  "tat.jc.finalizar": "Finish match · decision / disqualification",
  "tat.jc.decision": "Center Judge decision",
  "tat.jc.superioridadHong": "Superiority Hong",
  "tat.jc.superioridadChung": "Superiority Chung",
  "tat.jc.ganadorHong": "Winner Hong",
  "tat.jc.ganadorChung": "Winner Chung",
  "tat.jc.dqDirecta": "Direct disqualification",
  "tat.jc.dqHong": "Disqualify HONG",
  "tat.jc.dqChung": "Disqualify CHUNG",
  "tat.motivo.noPresentacion": "Reason: No-show (walkover)",
  "tat.motivo.conducta": "Reason: Unsportsmanlike conduct",
  "tat.motivo.decision": "Reason: Center Judge decision",
  "tat.jc.declarar.mensaje":
    "Declare {nombre} the winner? This decision pauses the match and locks all screens until the Center Judge closes the alert.",
  "tat.jc.declarar.confirmar": "DECLARE WINNER",
  "tat.jc.dq.titulo": "DISQUALIFICATION",
  "tat.jc.dq.mensaje":
    "Disqualify {nombre} ({color}) for \"{motivo}\"? {rival} will be the winner and the match will close.",
  "tat.jc.dq.confirmar": "DISQUALIFY",
  "tat.jc.guardarNuevo.titulo": "SAVE AND NEW MATCH",
  "tat.jc.guardarNuevo.mensaje": "Save this match and start a new one? The points will be recorded in the report.",
  "tat.guardarNuevoLabel": "SAVE + NEW",
  "tat.jc.reiniciarMarcador.titulo": "RESET SCOREBOARD",
  "tat.jc.reiniciarMarcador.mensaje":
    "Reset the scoreboard? The points will be lost. Use 'Save + New' if you want to keep them.",
  "tat.reiniciarLabel": "RESET",
  "tat.jc.deshacerHong": "↩ Undo Hong",
  "tat.jc.deshacerChung": "↩ Undo Chung",
  "tat.guardarNuevoBtn": "Save + New",
  "tat.jc.reinicioTotal": "Full Reset",
  "tat.jc.historial.titulo": "Match points · void",
  "tat.jc.anular.titulo": "VOID POINT",
  "tat.jc.anular.mensaje":
    "Void \"{punto}\" ({pts}) from {juez} for {nombre}? A note will remain in the match record.",
  "tat.jc.anular.confirmar": "VOID",
  "tat.jc.anularBtn": "Void",
  "tat.jc.historial.nota":
    "Void a specific point or penalty, not just the last one. Winner decisions are not voided here (use Full Reset if the match was closed wrongly).",
  "tat.jc.log.titulo": "Match log",
  "tat.jc.log.nota":
    "Real time · timer time (⏱ running / ⏸ paused) · action. Full log from the start of the match; it is archived when using SAVE + NEW.",
  "tat.jc.cronoCorriendo": "Timer running",
  "tat.jc.cronoPausa": "Timer paused",

  // ── Tatami: combate por rondas ──
  "tat.r.descanso": "Rest",
  "tat.r.rondaPara": "{ronda} to {nombre}",
  "tat.r.rondasGanadas": "Rounds won: {n} of {total}",
  "tat.r.parada.tiempo": "End of time",
  "tat.r.parada.diferencia": "{n}-point gap",
  "tat.r.parada.central": "Round stopped",
  "tat.r.propuestas.desc":
    "Recorded offline. A point takes more than one judge, so these are not added on their own: compare them, correct the scoreboard if needed, and discard them.",
  "tat.r.juez.conto": "Counted",
  "tat.r.juez.faltaOtro": "Marked by {n} of {total} judges",
  "tat.r.juez.faltanNombres": "Waiting for the competitors' names.",
  "tat.r.juez.prueba": "Not started yet: anything you press now is a test.",
  "tat.r.juez.parada": "Round stopped. You can still score a last-second hit.",
  "tat.r.juez.descanso": "No scoring during the rest period.",
  "tat.r.juez.reconectado":
    "Connection recovered: your record was already sent to the table. The Center Judge will read it and this notebook will clear itself.",
  "tat.r.jc.iniciar": "▶ Start {ronda}",
  "tat.r.jc.reanudar": "▶ Resume",
  "tat.r.jc.acabar": "End the round",
  "tat.r.jc.cerrar": "Close {ronda}: {nombre} wins it",
  "tat.r.jc.cerrarCombate": "Close {ronda}: {nombre} wins the match",
  "tat.r.jc.laGana": "{nombre} wins it",
  "tat.r.jc.seguir": "▶ Continue the round",
  "tat.r.jc.seguirNota": "Senior semifinals and finals are not cut short: continue it.",
  "tat.r.jc.saltarDescanso": "Skip the rest",
  "tat.r.jc.reabrir": "↩ Reopen {ronda}",
  "tat.r.jc.reabrirCombate": "↩ Reopen the match",
  "tat.r.jc.gano": "🏆 {nombre} won",
  "tat.r.jc.por.puntos": "Goes to {nombre}, {hong}–{chung}.",
  "tat.r.jc.por.giro": "Tied at {n}. Goes to {nombre} on turning-kick points, {hong}–{chung}.",
  "tat.r.jc.por.faltas": "{rival} reached {n} penalties: it goes to {nombre}.",
  "tat.r.jc.por.jueces": "Tied at {n}, and on turning-kick points too. The judges decide: have them point to a side.",
  "tat.r.jc.faltas": "Penalties · the point goes to the opponent",
  "tat.r.jc.alFinal": "exit, fall or avoid, last {n}\u00a0s",
  "tat.r.jc.formato": "{nombre} · best of {n} rounds",
  "tat.r.jc.corregir": "Correct points",
  "tat.r.jc.corregirNota":
    "Only after meeting with the judges. To correct a closed round, reopen it first.",
  "tat.r.jc.sueltos": "Unmatched presses",
  "tat.r.jc.sueltosN": "{n} unmatched",
  "tat.r.jc.duracion": "Length:",
  "tat.r.jc.reiniciarReloj": "Reset the clock",
  "tat.r.jc.historial": "Round points · void",
  "tat.r.jc.historialNota":
    "Void any point or penalty of the open round. To change a closed round, reopen it first.",
  "tat.r.jc.sinConexion":
    "Offline: your penalties are saved on this device. Keep time manually; the full detail is at the bottom of this screen.",
  "tat.r.jc.reconectado":
    "Connection recovered. Enter what you noted, at the bottom of this screen, on the scoreboard, then delete it there.",

  "tat.fig.categoriaAria": "Forms category",
  "tat.fig.selectCategoria": "— Select the category —",
  "tat.fig.eligeCategoria": "⚠️ Choose a category to add competitors and begin.",
  "tat.fig.descPlaceholder": "Public description (opt.) — e.g.: Intermediate 15-17 years",
  "tat.fig.jcTatami": "Center Judge · Tatami {n}",
  "tat.fig.cerrarPuntuacion": "Close Scoring",
  "tat.fig.errorCategoria": "Enter the category name using only letters and spaces.",
  "tat.fig.completas": "Scores complete — podium visible",
  "tat.fig.podioAparece": "The podium appears once all scores are complete",
  "tat.fig.competidores": "Competitors",
  "tat.fig.agregarBtn": "+ Add",
  "tat.fig.maxAlcanzado": "Maximum of {n} competitors reached.",
  "tat.fig.nombreComp": "Competitor name",
  "tat.fig.club": "Club / Team (opt.)",
  "tat.fig.agregar": "Add",
  "tat.fig.especialLabel": "Special category — gets its own first place without affecting the rest of the podium",
  "tat.fig.especial": "Special",
  "tat.fig.desempate": "Tiebreak",
  "tat.fig.reevaluando": "Re-evaluating",
  "tat.fig.enTurno": "UP NOW",
  "tat.fig.titleCalificado": "Already fully scored (their marks are immutable)",
  "tat.fig.titleDesempate": "Tiebreak in progress: only tied competitors can present",
  "tat.fig.titlePendiente": "The current competitor still has pending scores",
  "tat.fig.turnoCurso.titulo": "TURN IN PROGRESS",
  "tat.fig.turnoCurso.mensaje":
    "You cannot activate another competitor: the current one is missing a judge's score. Wait until everyone confirms.",
  "tat.fig.activar": "ACTIVATE",
  "tat.fig.eliminarTitle": "Delete competitor",
  "tat.fig.eliminar.titulo": "DELETE COMPETITOR",
  "tat.fig.eliminar.mensaje": "Are you sure you want to delete \"{nombre}\"{club}?{notas} This action cannot be undone.",
  "tat.fig.eliminar.notas": " The scores judges already recorded for them will be lost.",
  "tat.fig.eliminar.confirmar": "DELETE",
  "tat.fig.agregaComp": "Add competitors to begin",
  "tat.fig.criterios": "Scoring Criteria",
  "tat.fig.empatePuesto": "Tie at place {n} — they must break the tie",
  "tat.fig.reevaluarBtn": "Re-evaluate",
  "tat.fig.reevaluar.titulo": "RE-EVALUATE TIE",
  "tat.fig.reevaluar.mensaje":
    "Tiebreak presentation for: {nombres}. ONLY their scores will be cleared so the judges evaluate them again; the podium stays hidden until complete. The special category is not affected and a note will remain in the report.",
  "tat.fig.reevaluar.confirmar": "RE-EVALUATE",
  "tat.fig.guardarNueva.titulo": "SAVE AND NEW CATEGORY",
  "tat.fig.guardarNueva.mensaje":
    "Save \"{nombre}\" and start a new category? The ranking and scores will be recorded in the report.",
  "tat.fig.agregaAntes": "Add competitors before saving.",
  "tat.fig.reiniciar.titulo": "RESET FORMS",
  "tat.fig.reiniciar.mensaje":
    "Reset the forms category? Competitors and all scores will be lost. Use 'Save + New' if you want to keep them.",
  "tat.reiniciarBtn": "Reset",
  "tat.fig.podioAuto":
    "The podium will appear automatically on the public display once every competitor has been scored on all their criteria.",
  "tat.fig.log": "Log",

  "tat.fig.notaRango": "The score must be between 0.00 and {max}.",
  "tat.fig.jcNombreValido": "The Center Judge must enter a valid category name.",
  "tat.fig.notaFormato": "Enter the score with digits, for example 875 for 8.75.",
  "tat.fig.califica": "YOU SCORE:",
  "tat.fig.maxPts": "Max",
  "tat.fig.soloNumeros1": "Type only the digits:",
  "tat.fig.soloNumeros2": "becomes",
  "tat.fig.guardada": "✓ SCORE SAVED:",
  "tat.fig.guardarPuntuacion": "✓ SAVE SCORE",
  "tat.fig.noParticipa": "{rol} does not participate in this category",
  "tat.fig.noParticipaDesc":
    "The Center Judge set up forms with {n} corner judges. Your mark would not count in the total.",
  "tat.fig.offDesc":
    "Offline: write down the competitor and your mark here; they are saved on this device even if you reload. When the connection returns, enter them through the normal flow when the Center Judge activates each competitor, or dictate them to the table.",
  "tat.fig.anotarLocal": "Write local mark",
  "tat.fig.notaEj": "Mark (e.g.: 8.50)",
  "tat.fig.guardarNota": "Save mark",
  "tat.fig.reconectadoDesc":
    "Connection recovered. Re-enter these marks when the Center Judge activates each competitor (or dictate them to the table) and then delete the record.",
  "tat.fig.jcOffDesc":
    "Offline: write down each competitor and the marks the judges dictate to you here; they are saved on this device even if you reload. When the connection returns, activate each competitor so the judges can enter them.",
  "tat.fig.jcReconectadoDesc":
    "Connection recovered. Activate each competitor so the judges can enter these marks, and then delete the record.",
  "tat.fig.esperandoNombre": "Waiting for category name...",
  "tat.fig.esperandoNombreDesc": "The Center Judge must enter a valid name using only letters and spaces.",
  "tat.fig.esperandoComp": "Waiting for competitors...",
  "tat.fig.esperandoCompDesc": "The Center Judge will add the competitors.",
  "tat.fig.esperandoAuth": "Waiting for authorization...",
  "tat.fig.esperandoAuthDesc": "The Center Judge must activate the competitor's turn.",
  "tat.fig.sinCriterio": "You have no criterion assigned.",
  "tat.fig.sinCriterioDesc": "This role is not configured in the current criteria.",

  "tat.pant.esperandoParticipantes": "Waiting for participants...",
  "tat.pant.enTurno": "Up now",
  "tat.pant.total": "Total",
  "tat.pant.puntuacionesCurso": "Scoring in progress",
  "tat.pant.todasRegistradas": "All scores recorded — waiting for podium",
  "tat.pant.esperandoSiguiente": "Waiting for the next competitor",
  "tat.pant.catEspecial": "Special Category",
  "tat.pant.compartenPuesto": "Shared place",
  "tat.pant.desempatePendiente": "Tiebreak pending",
  "tat.pant.proximo": "Next",
  "tat.pant.proximos": "Up next:",
  "tat.pant.podioFinal": "🏆 Final podium",
  "tat.pant.sonidoOn": "🔊 Sound ON",
  "tat.pant.sonidoOff": "🔇 Sound OFF",
  "tat.pant.sonidoOnTitle": "Mute the display sounds",
  "tat.pant.sonidoOffTitle": "Enable sounds (points, penalties, gong, turns and podium)",

  "comp.volverPanel": "← Back to panel",
  "comp.titulo": "Competitors",
  "comp.desc":
    "Athletes registered in the system. From here (or from each championship) you enroll them to compete; their data enables automatic bracket generation.",
  "comp.importarExcel": "📥 Import Excel",
  "comp.nuevo": "+ New competitor",
  "comp.actualizado": "Competitor updated.",
  "comp.registrado": "Competitor registered in the system.",
  "comp.errorGuardar": "Could not save the competitor.",
  "comp.desactivadoMsg": "\"{nombre}\" deactivated.",
  "comp.reactivadoMsg": "\"{nombre}\" reactivated.",
  "comp.errorEstado": "Could not change the status.",
  "comp.eliminar.titulo": "Delete competitor",
  "comp.eliminar.mensaje":
    "Delete \"{nombre}\" from the system? Their championship enrollments are also deleted (already drawn brackets don't change). If you only want to hide them, use \"Deactivate\".",
  "comp.eliminado": "Competitor deleted.",
  "comp.errorEliminar": "Could not delete.",
  "comp.editarTitulo": "Edit competitor",
  "comp.nuevoTitulo": "New competitor",
  "comp.notaDatos":
    "Birth date, gender, belt group and weight are the data automatic bracket generation uses to place them in their category. You can complete them later.",
  "comp.guardando": "Saving...",
  "comp.registrar": "Register",
  "comp.buscar": "Search by name, ID or club",
  "comp.verInactivos": "Show inactive",
  "comp.deTotal": "{n} of {total}",
  "comp.vacio": "No competitors yet. Register them one by one or import an Excel file.",
  "comp.sinCoincidencias": "No competitor matches the search.",
  "comp.especialTitle":
    "Special category: in forms they get 1st place without affecting the normal ranking",
  "comp.especialBadge": "⭐ Special",
  "comp.campeonatos": "championship(s)",
  "comp.doc": "ID:",
  "comp.creadoEl": "Registered:",
  "comp.actualizadoEl": "Updated:",
  "comp.anios": "years old",
  "comp.masc": "Male",
  "comp.fem": "Female",
  "comp.cinturonLabel": "Belt",

  "form.nombre": "Full name *",
  "form.max": "(max. {n})",
  "form.nombreMin": "(min. {n})",
  "form.nombrePh": "E.g.: Ana María Pérez",
  "form.documento": "ID number",
  "form.soloNumeros": "(digits only)",
  "form.documentoPh": "Identification",
  "form.fechaNacimiento": "Birth date",
  "form.rangoEdad": "({min}–{max} years)",
  "form.genero": "Gender",
  "form.sinDefinir": "Not set",
  "form.masculino": "Male",
  "form.femenino": "Female",
  "form.cinturon": "Belt",
  "form.grupoFlecha": "→ group {grupo}",
  "form.grupoAuto": "(the group is detected automatically)",
  "form.arte": "Martial art",
  "form.arteOtra": "Other…",
  "form.arteOtraPh": "Which one?",
  "form.cinturonPh": "Belt or grade",
  "form.grupo": "Group they compete in",
  "form.grupoElige": "(from another art: you choose it)",
  "form.peso": "Weight (kg)",
  "form.rango": "({min}–{max})",
  "form.pesoPh": "E.g.: 62.5",
  "form.club": "Club / Academy",
  "form.clubPh": "E.g.: Club Dinamyt",
  "form.especialTitle":
    "In forms, special-category competitors get 1st place without affecting the normal ranking.",
  "form.especial": "Special category",
  "form.especialDesc":
    " — the system detects it when generating brackets: in forms they get 1st place without affecting the normal ranking.",

  "excel.titulo": "📥 Import from Excel",
  "excel.desc":
    "Upload an .xlsx sheet with the competitors. Use the template to learn the format: existing ones (same ID or name) are updated, new ones are registered{inscribe}.",
  "excel.descInscribe": " and all of them are enrolled in this championship",
  "excel.plantilla": "⬇️ Download template",
  "excel.plantillaError": "Could not download the template.",
  "excel.archivoAria": "Competitors Excel file",
  "excel.importando": "Importing...",
  "excel.importar": "Import",
  "excel.importarError": "Could not import the file.",
  "excel.resumen": "{creados} new · {actualizados} updated",
  "excel.inscritos": " · {n} enrolled",
  "excel.fila": "Row {fila}: {error}",
  "excel.masErrores": "... and {n} more errors",

  "ins.volver": "← Back to championship",
  "ins.desc":
    "{n} enrolled. Enroll registered athletes, create new ones or import the list from Excel; then generate the brackets automatically.",
  "ins.inscrito": "{nombre} enrolled.",
  "ins.errorInscribir": "Could not enroll.",
  "ins.registradoInscrito": "{nombre} registered and enrolled.",
  "ins.errorRegistrar": "Could not register.",
  "ins.actualizada": "Enrollment updated.",
  "ins.errorActualizar": "Could not update.",
  "ins.esteCompetidor": "this competitor",
  "ins.quitar.titulo": "Remove enrollment",
  "ins.quitar.mensaje":
    "Remove \"{nombre}\" from this championship? The competitor remains registered in the system.",
  "ins.eliminada": "Enrollment removed.",
  "ins.errorQuitar": "Could not remove the enrollment.",
  "ins.modalidades": "Disciplines they compete in",
  "ins.inscribirRegistrado": "+ Enroll registered",
  "ins.panelRegistrado": "Enroll a registered competitor",
  "ins.sinDatos": "No categorization data",
  "ins.cambiar": "Change",
  "ins.sinCandidatos":
    "No competitors available with that search (are they all enrolled already?). Create them with «New competitor».",
  "ins.pesoInscribir": "Weight at enrollment (optional, kg):",
  "ins.pesoActual": "Current: {peso}",
  "ins.inscribiendo": "Enrolling...",
  "ins.inscribir": "Enroll",
  "ins.datosViejos.titulo": "⚠️ Data last updated {n} days ago",
  "ins.datosViejos.desc":
    "{nombre} was last updated on {fecha}. Their weight and belt may have changed: verify them before enrolling in this championship, or continue with the same data.",
  "ins.actualizarInscribir": "✓ Update and enroll",
  "ins.continuarMismos": "Continue with the same data",
  "ins.datosAlDia": "✓ Data up to date (updated {n} day(s) ago)",
  "ins.panelNuevo": "New competitor (registered in the system and enrolled)",
  "ins.registrarInscribir": "Register and enroll",
  "ins.filtrar": "Filter enrolled",
  "ins.vacio":
    "No one enrolled yet. Use «Enroll registered», «New competitor» or import the list from Excel.",
  "ins.eliminadoComp": "(competitor deleted)",
  "ins.sinModalidades": "⚠ No disciplines",
  "ins.pesoInscripcion": "Enrollment weight (kg):",
  "ins.pesoActualAtleta": "Athlete's current: {peso}",
  "ins.sinDato": "No data",

  "ins.tab.pendientes": "Pending",
  "ins.tab.aceptadas": "Accepted",
  "ins.tab.rechazadas": "Rejected",
  "ins.tab.aria": "Enrollment status",
  "ins.pendientes.desc":
    "Requests sent by masters. They do not count as enrolled and do not enter the brackets until you accept them.",
  "ins.pendientes.vacio": "No requests to review.",
  "ins.rechazadas.desc":
    "Requests you denied. They do not take part, but you can reconsider them.",
  "ins.rechazadas.vacio": "No rejected requests.",
  "ins.rechazadas.motivo": "Reason: {motivo}",
  "ins.rechazadas.sinMotivo": "Rejected with no reason recorded.",
  "ins.reconsiderar": "✓ Reconsider and accept",
  "ins.solicitadaEl": "Requested on {fecha}",
  "ins.filtrarEstado": "Filter in this tab",

  "sync.exportar": "⬆️ Export",
  "sync.importar": "⬇️ Import",
  "sync.exportando": "Exporting...",
  "sync.exportado": "Package downloaded.",
  "sync.errorExportar": "Could not export the package.",
  "sync.exportarCampeonato": "⬆️ Export championship",
  "sync.exportarCampeonato.desc":
    "Downloads a file with the WHOLE championship so you can open it in the other installation (the local one for the event, or the internet one). Passwords never travel in the package.",
  "sync.incluir": "Include in the package",
  "sync.incluir.usuarios": "Masters and judges (with their assigned tatamis)",
  "sync.incluir.competidores": "Competitors and enrollments",
  "sync.incluir.llaves": "Generated brackets",
  "sync.paraElEvento": "For the event: lock this championship here",
  "sync.paraElEvento.desc":
    "Once downloaded, the internet copy becomes read-only: nobody can touch enrollments, brackets or tatamis while the championship runs on the event PC. Leave it unchecked for a test copy (the rehearsal).",
  "sede.titulo": "Running on the event PC",
  "sede.desc":
    "Handed over on {desde} by {por}. Here you can only look: enrollments, brackets and tatamis are locked so there are never two versions of the championship. Take it back once the results have been uploaded.",
  "sede.devolver": "Bring it back online",
  "sede.devolver.titulo": "Bring the championship back online?",
  "sede.devolver.mensaje":
    "It becomes editable here again. Only do it once the event is over and its results have been uploaded: if the event PC is still scoring, there would be two versions of the championship.",
  "sede.devuelto": "The championship is run from here again.",
  "sede.cedido": "Package downloaded. The championship is locked here while it runs on the event PC.",
  "sede.error": "Could not change where the championship is run.",
  "envivo.activa": "Live publishing: the event PC publishes its results here every few minutes (until {hasta}).",
  "envivo.ultima": "Last snapshot received: {hora}",
  "envivo.ninguna": "No snapshot has arrived yet.",
  "envivo.retirada": "No live publishing: the key was withdrawn or expired. Results will be uploaded at the end (or with a new download of the package, which hands over a new key).",
  "envivo.retirar": "Withdraw the key",
  "envivo.retirar.titulo": "Withdraw the publishing key?",
  "envivo.retirar.mensaje": "The event PC will stop publishing its results here during the event. Do it if you think the key (it travels inside the package) is in the wrong hands. The championship stays locked here and its results will be uploaded at the end.",
  "envivo.retirada.ok": "Key withdrawn: the event PC can no longer publish live.",
  "envivo.retirar.error": "Could not withdraw the key.",
  "sync.llaveEnElPaquete": "This championship is already locked here: the package carries the key to publish results live from the event PC.",
  "sync.importarCampeonato": "⬇️ Import championship",
  "sync.importarPanel.desc":
    "Upload the .json file exported from the other installation. You will first see what is going to happen; nothing is saved until you confirm.",
  "sync.archivoAria": "Package .json file",
  "sync.analizar": "Analyze file",
  "sync.analizando": "Analyzing...",
  "sync.confirmar": "✓ Confirm and import",
  "sync.importando": "Importing...",
  "sync.vistaPrevia": "This is what will happen",
  "sync.origen": "Exported by {admin} · {fecha}",
  "sync.sinCambios": "The package brings nothing new: everything already matches here.",
  "sync.contadores": "{nuevos} new · {actualizados} updated · {omitidos} skipped",
  "sync.identidades": "Ecosystem identities",
  "sync.identidadesDetalle": "{enlazadas} linked · {omitidas} not linked",
  "sync.avisos": "Notices",
  "sync.copia": "Copy brought from the VPS",
  "sync.copiaExportada": "exported on {fecha}",
  "sync.copiaHace": "{horas} h ago",
  "sync.copiaDe": "by {admin}",
  "sync.copiaVieja": "More than a day has passed since it left the VPS. If there is still a connection, download it again — once the first bracket goes live you no longer can.",
  "sync.modo": "If the championship already exists here",
  "sync.modo.fusionar": "Merge",
  "sync.modo.fusionar.desc":
    "Adds what is missing and updates what changed. Deletes nothing.",
  "sync.modo.reemplazar": "Replace",
  "sync.modo.reemplazar.desc":
    "Leaves the championship identical to the package, deleting the enrollments and pending brackets already here.",
  "sync.forzar":
    "The event already started in this installation. Import anyway (brackets already under way are always kept).",
  "sync.errorImportar": "Could not import the package.",
  "sync.seccion.usuarios": "Masters and judges",
  "sync.seccion.competidores": "Competitors",
  "sync.seccion.tatamis": "Tatamis",
  "sync.seccion.asignaciones": "Judge assignments",
  "sync.seccion.inscripciones": "Enrollments",
  "sync.seccion.llaves": "Brackets",
  "subida.pendientes": "{n} championship(s) with results waiting to be uploaded",
  "subida.alDia": "This installation's results are uploaded.",
  "subida.subirAhora": "Upload now",
  "subida.subiendo": "Uploading…",
  "subida.destino": "Destination: {destino}",
  "subida.ultimoIntento": "last attempt {min} min ago",
  "subida.ultimoError": "Last error: {error}",
  "subida.listo": "Results uploaded.",
  "subida.quedan": "{n} still waiting: check the last error.",
  "subida.error": "The results could not be uploaded.",
  "subida.motivo.sin_destino": "This installation has nowhere to upload to (CAMPEONATOS_ONLINE_URL is missing, or does not start with https://). They can be carried by hand: Reports → Export results.",
  "subida.motivo.subiendo": "Uploading right now. It will refresh in a minute.",
  "subida.motivo.sin_sesion": "To upload them, sign in with your DINAMYT account (needs internet): with your session they upload on their own.",
  "subida.motivo.en_combate": "A match is running: they will upload when it ends.",
  "subida.envivo.titulo": "Live publishing",
  "subida.envivo.activa": "{nombre}: published online every few minutes (until {hasta}).",
  "subida.envivo.ultimo": "Last sent {min} min ago.",
  "subida.envivo.aunNada": "Nothing sent yet (no results, or no internet).",
  "subida.envivo.rechazada": "{nombre}: the internet installation rejected the key (withdrawn, expired, or the championship went back online). Results will upload at the end, with your DINAMYT session.",
  "subida.envivo.caducada": "{nombre}: the publishing key expired. Results will upload at the end, with your DINAMYT session.",
  "subida.envivo.sinDestino": "{nombre}: the package carries the key to publish live, but CAMPEONATOS_ONLINE_URL (https) is missing from this PC's configuration.",

  "maestro.invitado": "Invitation",
  "maestro.organiza": "Organized by: {org}",
  "inv.titulo": "Invited clubs",
  "inv.ayuda": "Masters of the clubs you invite will see this championship and register their students, even if you did not create their accounts. The masters you created still see it without an invitation.",
  "inv.ayudaSolo": "Only the clubs on this list can register, including those of your own masters (for them, inviting their club by name is enough). What is already registered stays.",
  "inv.soloInvitados": "Invited clubs only",
  "inv.errorSolo": "It could not be changed. Try again.",
  "inv.ninguno": "You have not invited any club yet.",
  "inv.invitar": "Invite a club",
  "inv.buscar": "Search by name…",
  "inv.invitarBoton": "Invite",
  "inv.invitarPorNombre": "Invite “{nombre}” by name",
  "inv.yaInvitado": "Already invited",
  "inv.afiliado": "Affiliated",
  "inv.retirar": "Withdraw",
  "inv.soloNombre": "name only",
  "inv.soloNombreAyuda": "Invited by name, with no connection to DINAMYT: it is recorded, but it does not let in masters from outside your workspace.",
  "inv.sinDirectorio": "No connection to the DINAMYT directory: clubs are invited by typing their name, and that invitation does not open the door to masters from outside your workspace.",
  "inv.estado.invitado": "Invited",
  "inv.estado.aceptado": "Taking part",
  "inv.estado.retirado": "Withdrawn",
  "inv.errorInvitar": "Could not invite the club.",
  "inv.errorRetirar": "Could not withdraw the invitation.",
  "sync.seccion.invitaciones": "Invited clubs",
  "sync.exportarUsuarios": "⬆️ Export users",
  "sync.importarUsuarios": "⬇️ Import users",
  "sync.exportarCompetidores": "⬆️ Export competitors",
  "sync.importarCompetidores": "⬇️ Import competitors",

  "gen.titulo": "⚡ Automatic bracket generation —",
  "gen.desc":
    "1) Set up the categories per discipline. 2) Review how the enrolled athletes are distributed. 3) Generate the brackets with an automatic draw. The manual bracket flow remains available and is not affected.",
  "gen.pasoAria": "Step",
  "gen.paso1": "1 · Categories",
  "gen.paso2": "2 · Preview and generation",
  "gen.configGuardada": "Settings saved.",
  "gen.errorConfig": "Could not save the settings.",
  "gen.errorPreview": "Could not compute the preview.",
  "gen.confirm.titulo": "Generate brackets automatically",
  "gen.confirm.mensaje":
    "Brackets will be created for {n} section(s) with 2+ competitors{destino}.{resorteo} Manually created brackets and active/finished ones are not touched.",
  "gen.confirm.tatamis": ", distributed among the tatamis",
  "gen.confirm.pool": ", in the pool (no tatami)",
  "gen.confirm.resorteo": " PENDING automatic brackets will be re-drawn.",
  "gen.confirm.generar": "Generate",
  "gen.errorGenerar": "Could not generate the brackets.",
  "gen.sugerida":
    "This is the suggested configuration. Adjust it to your tournament (belts competing together, age ranges and weight cuts) and save it.",
  "gen.guardarVer": "Save and see preview →",
  "gen.soloGuardar": "Save only",
  "gen.calculando": "Computing sections...",
  "gen.calcular": "Compute preview",
  "gen.inscritos": "enrolled",
  "gen.seccionesCon": "sections with competitors",
  "gen.listasPara": "ready for bracket (2+)",
  "gen.avisos": "warnings",
  "gen.verVacias": "Show empty sections",
  "gen.sinSeccion": "⚠ Competitors without a section",
  "gen.sinSeccionNota":
    "Complete the competitor's data (in Competitors) or adjust the categories to include them, and recompute.",
  "gen.ningunaSeccion":
    "No section has competitors yet. Enroll athletes with their complete data and recompute.",
  "gen.generarTitulo": "Generate brackets",
  "gen.repartir": "Distribute among the tatamis",
  "gen.repartirDesc":
    " — assigns the brackets in rotation to the active tatamis. Unchecked, they stay in the pool to assign by hand.",
  "gen.resortear": "Re-draw pending ones",
  "gen.resortearDesc":
    " — if a section already has a pending automatic bracket, it is deleted and drawn again (useful after changing enrollments). Active/finished and manual ones are never touched.",
  "gen.generando": "Generating...",
  "gen.generarBtn": "⚡ Generate brackets",
  "gen.recalcular": "Recompute",
  "gen.verLlaves": "See championship brackets →",
  "gen.competidores": "competitors",
  "gen.omitidas": "{n} section(s) skipped",
  "gen.incluir": "Include in generation",
  "gen.genero": "Gender",
  "gen.generoSeparado": "Male and Female separately",
  "gen.generoMixto": "Mixed (single branch)",
  "gen.cinturones": "Belts",
  "gen.cinturonesHint":
    "Choose a range and add it as a label. With no labels, all belts compete together.",
  "gen.edades": "Ages (completed years)",
  "gen.edadesDelAnio": "Ages (the one they turn that year)",
  "gen.edadesHint":
    "Type from/to and add: 12 to 14 → «12-14» · only from 18 → «18+» · only up to 11 → «-11». With no labels, all ages together.",
  "gen.pesos": "Weights (kg)",
  "gen.pesosHint":
    "Same as age: 50 to 60 → «50-60» · only from 70 → «70+» · only up to 50 → «-50». With no labels, no weight division.",
  "gen.pesosOficiales": "Use the weights in the rules",
  "gen.pesosOficialesDesc":
    " — by gender, for ages {edades}. For any other age, or in mixed divisions, the ones you add here are used.",
  "gen.chipActiva": "Click to disable",
  "gen.chipInactiva": "Disabled — click to enable",
  "gen.chipQuitar": "Remove {etiqueta}",
  "gen.rangoAria": "Belt range to add",
  "gen.todosCubiertos": "All belt groups are already covered.",
  "gen.agrupa": "Groups: {grupos}",
  "gen.desdeMayor": "«From» cannot be greater than «to».",
  "gen.seCruza": "«{nuevo}» overlaps with «{otro}».",
  "gen.desde": "from",
  "gen.hasta": "to",
  "gen.a": "to",
  "gen.comp1": "1 competitor",
  "gen.compN": "{n} competitors",
  "gen.insuficiente": "not enough",
  "gen.llaveGenerada": "Bracket already generated ({estado})",

  "llv.titulo": "Brackets and Groups —",
  "llv.desc":
    "Create combat (elimination) brackets or forms groups, assign them to a tatami —or leave them in the pool to assign later— and activate them from the Center Judge panel. Each bracket shows its status: pending, active or finished.",
  "llv.estado.pendiente": "Pending",
  "llv.estado.activa": "Active",
  "llv.estado.terminada": "Finished",
  "llv.maxComp": "Maximum {n} competitors.",
  "llv.yaEnLista": "\"{nombre}\" is already on the list.",
  "llv.quitarComp.titulo": "Remove competitor",
  "llv.quitarComp.mensaje": "Remove \"{nombre}\"{club} from the list?",
  "llv.seleccionaCat": "Select or type the category.",
  "llv.escribeNombre": "Type the bracket name.",
  "llv.minFiguras": "A forms group needs at least {n} competitors.",
  "llv.minCombate":
    "An elimination bracket needs at least 3 competitors. With only 2, run a normal match from the tatami.",
  "llv.actualizada": "Bracket updated.",
  "llv.grupoCreado": "Forms group created.",
  "llv.creada": "Bracket created with random draw.",
  "llv.errorGuardar": "Error while saving.",
  "llv.errorResultado": "Could not record the result.",
  "llv.pdfOk": "Bracket PDF downloaded.",
  "llv.pdfError": "Could not generate the bracket PDF.",
  "llv.eliminar.titulo": "Delete bracket",
  "llv.eliminar.mensaje": "Delete \"{nombre}\"? Its content and results will be lost.",
  "llv.eliminada": "Bracket deleted.",
  "llv.errorEliminar": "Could not delete the bracket.",
  "llv.filtroTipoAria": "Filter by type",
  "llv.todas": "All",
  "llv.filtroEstadoAria": "Filter by status",
  "llv.todosEstados": "All statuses",
  "llv.pendientes": "Pending",
  "llv.activas": "Active",
  "llv.terminadas": "Finished",
  "llv.filtroTatamiAria": "Filter by tatami",
  "llv.todosTatamis": "All tatamis",
  "llv.sinAsignar": "Unassigned (pool)",
  "llv.nueva": "+ New",
  "llv.editarForm": "Edit",
  "llv.nuevoGrupo": "New forms group",
  "llv.editarGrupo": "Edit forms group",
  "llv.nuevaLlave": "New elimination bracket",
  "llv.editarLlave": "Edit elimination bracket",
  "llv.tipoAria": "Bracket type",
  "llv.combateTab": "⚔️ Combat",
  "llv.figurasTab": "🥋 Forms",
  "llv.otraCategoria": "Other category…",
  "llv.nombrePh": "Bracket name (e.g.: JUNIOR COMBAT -60KG)",
  "llv.categoriaPh": "Type the category (letters only)",
  "llv.competidoresMin": "Competitors ({n}) · minimum {min}",
  "llv.notaFiguras":
    "The group is queued and the Center Judge activates it from the tatami: it loads all competitors at once and builds the podium as they are scored. Without a tatami it stays in the pool to assign later.",
  "llv.notaCombate":
    "The system draws the positions and assigns byes automatically. Editing competitors re-draws the board. Without a tatami the bracket stays in the pool.",
  "llv.crearGrupo": "Create group ({n})",
  "llv.crearSortear": "Create and Draw ({n})",
  "llv.vacio":
    "No brackets or groups created. Create one with the competitor list; combat ones generate the board with a draw and forms groups are scored from the tatami.",
  "llv.sinFiltros": "No brackets match the filters.",
  "llv.autoTitle": "Generated automatically from the enrollments",
  "llv.auto": "⚡ Auto",
  "llv.sinTatami": "No tatami",
  "llv.rondas": "round(s)",
  "llv.notaEditableFig": "Edit the competitors, the category or the tatami while it is pending.",
  "llv.notaNoEditableFig": "Active or finished group: it is not edited so the podium is not affected.",
  "llv.notaMarcar":
    "Tap a competitor to mark them as winner; tap again to correct. It also advances on its own from the tatami.",
  "llv.pdfFigTitle": "Competitor list for printing",
  "llv.pdfCombTitle": "Draw board for printing / posting on the board",
  "llv.sinCompetidores": "No competitors.",
  "llv.podio": "🏆 Podium",

  "llv.seleccionarCombinar": "Select \"{nombre}\" to combine",
  "llv.combinarBtn": "⧉ Combine ({n})",
  "llv.combinar.titulo": "Combine brackets",
  "llv.combinar.mensaje":
    "Combine {n} brackets into one? The competitors will be merged under \"{nombre}\", the board will be re-drawn and the original brackets will be deleted.",
  "llv.combinar.confirmar": "COMBINE",
  "llv.combinar.error": "Could not combine the brackets.",
  "llv.combinar.nota":
    "Check 2 or more pending brackets of the same type and combine them into one (automatic re-draw).",
  "llv.mover.label": "Move to…",
  "llv.mover.titulo": "Move competitor",
  "llv.mover.mensaje":
    "Move \"{nombre}\" from \"{origen}\" to \"{destino}\"? Both boards will be re-drawn.{vacia}",
  "llv.mover.origenVacia": " The source bracket will be left empty and deleted.",
  "llv.mover.confirmar": "MOVE",
  "llv.mover.error": "Could not move the competitor.",
  "llv.mover.competidores": "Competitors · move to another bracket",

  "bt.final": "Final",
  "bt.semifinal": "Semifinal",
  "bt.cuartos": "Quarterfinals",
  "bt.octavos": "Round of 16",
  "bt.ronda": "Round {n}",
  "bt.bye": "BYE (direct pass)",
  "bt.porDefinir": "To be defined",
  "bt.campeon": "Champion",
  "bt.bronce": "🥉 3rd place",
  "bt.enTurno": "Up now",
  "bt.marcarGanador": "Mark as winner",
  "podio.titulo": "Category podium",

  "lp.titulo": "Elimination Matches",
  "lp.mostrarPuntuacion": "Show scoreboard",
  "lp.mostrarArbol": "Show bracket",
  "lp.titleMarcador": "The public display will switch to the scoreboard",
  "lp.titleArbol": "The public display will switch to the bracket tree",
  "lp.publicoVe": "The public sees {que}. When the timer starts it switches to the scoreboard automatically.",
  "lp.elArbol": "the bracket tree",
  "lp.elMarcador": "the scoreboard",
  "lp.rojo": "(Red)",
  "lp.azul": "(Blue)",
  "lp.avanzaAuto": "When you press \"Save + New\" the winner advances in the bracket automatically.",
  "lp.soltar.titulo": "RELEASE MATCH",
  "lp.soltar.mensaje":
    "Release this elimination match? The scoreboard becomes free and the match stays pending in the bracket.",
  "lp.soltarLabel": "Release",
  "lp.soltarBtn": "Release",
  "lp.campeonLabel": "🏆 Champion:",
  "lp.pendientesN": "{n} pending match(es)",
  "lp.sigue": "Next ({ronda}):",
  "lp.activar.titulo": "ACTIVATE ELIMINATION MATCH",
  "lp.activar.mensaje":
    "{llave} · {ronda}: {c1} (Red) vs {c2} (Blue). The names will be loaded on the scoreboard with the timer paused.",
  "lp.activarLabel": "Activate",
  "lp.activarBtn": "Activate",
  "lp.enCola": "⏳ {n} more bracket(s) queued on this tatami — they appear when the current one ends.",

  "gf.titulo": "Forms Groups in queue",
  "gf.enCurso": "In progress: {nombre}",
  "gf.alGuardar": "When you save the category (\"New category\") this group is finished.",
  "gf.soltar.titulo": "RELEASE FORMS GROUP",
  "gf.soltar.mensaje":
    "Release \"{nombre}\"? It returns to the queue as pending and you can activate it again. Unsaved scores are discarded.",
  "gf.competidoresN": "{n} competitor(s)",
  "gf.activar.titulo": "ACTIVATE FORMS GROUP",
  "gf.activar.mensaje":
    "{n} competitor(s) from \"{nombre}\" will be loaded into the forms category. The name and description will be shown to the public.",
  "gf.enCola": "⏳ {n} more group(s) queued on this tatami.",

  "rep.titulo": "Reports —",
  "rep.subtitulo": "{n} records saved in this championship",
  "rep.general": "Championship general report",
  "rep.generando": "Generating...",
  "rep.excelZip": "Excel (ZIP)",
  "rep.excelCompleto": "Full Excel",
  "rep.pdfZip": "PDF (ZIP)",
  "rep.pdfCompleto": "Full PDF",
  "rep.dividir": "Split by tatami (ZIP)",
  "rep.registros": "Records",
  "rep.filtrarCat": "Filter by {nombre} ({tipo} scoring)",
  "rep.puntIndividualCorta": "individual",
  "rep.puntCombateCorta": "combat",
  "rep.seleccionados": "Selected",
  "rep.tatami": "Tatami",
  "rep.todosTatamis": "All tatamis",
  "rep.puntuacion": "Scoring",
  "rep.todas": "All",
  "rep.puntCombate": "Combat scoring",
  "rep.puntIndividual": "Individual scoring",
  "rep.categoria": "Category",
  "rep.todasCategorias": "All categories",
  "rep.desde": "From",
  "rep.hasta": "To",
  "rep.limpiar": "Clear",
  "rep.nSeleccionados": "{n} record(s) selected",
  "rep.descSelExcel": "Download selection (Excel)",
  "rep.descSelPdf": "Download selection (PDF)",
  "rep.limpiarSel": "Clear selection",
  "rep.cargandoRegistros": "Loading records...",
  "rep.sinRegistros": "No records match the current filters.",
  "rep.sinRegistrosNota": "Results are saved when the Center Judge presses \"Save + New\"",
  "rep.selTodos": "Select all visible",
  "rep.marcador": "Score",
  "rep.ganador": "Winner",
  "rep.jueces": "Judges",
  "rep.rondas": "Rounds",
  "rep.fecha": "Date",
  "rep.individual": "Individual",
  "rep.eliminacion": "Elimination · {ronda}",
  "rep.nComp": "{n} comp.",
  "rep.rojo": "Red",
  "rep.azul": "Blue",
  "rep.verPodio": "▾ View podium ({n})",
  "rep.ocultarPodio": "▲ Hide podium",
  "rep.verPodioLlave": "🏆 View bracket podium",
  "rep.completo": "Complete",
  "rep.incompleto": "Incomplete",
  "rep.desempateReev": "Tiebreak re-evaluated",
  "rep.empate": "Tie",
  "rep.especial": "Special",
  "rep.podioLlave": "Bracket podium",
  "rep.errorGenerar": "Could not generate the report.",

  "res.titulo": "Results",
  "res.sub": "Public results · Free access, no account",
  "res.cargando": "Loading results...",
  "res.errorConexion": "Could not connect to the server.",
  "res.sinCampeonatos": "There are no championships with results right now.",
  "res.pasoCampeonato": "1. Championship",
  "res.selecciona": "Select the championship",
  "res.nResultados": "{n} result(s)",
  "res.buscar": "🔎 Search your name among the competitors...",
  "res.buscarNota": "Type your name to instantly find your categories.",
  "res.filtroModalidad": "Discipline",
  "res.modTodas": "All",
  "res.modCombate": "Combat",
  "res.modFiguras": "Forms",
  "res.filtroCategoria": "Category",
  "res.todasCategorias": "All categories",
  "res.filtroTatami": "Tatami",
  "res.todosTatamis": "All tatamis",
  "res.limpiar": "Clear filters",
  "res.deTotal": "{n} of {total} results",
  "res.sinResultados": "No results in this championship yet.",
  "res.aLas": "Results as of {hora}",
  "res.aLas.envivo": "They refresh on their own every few minutes while the event lasts.",
  "res.publicados": "Published on {fecha}",
  "res.sinCoincidencias": "No result matches your search.",
  "res.podio": "🏆 Podium",
  "res.ranking": "Ranking",
  "res.ganador": "Winner",
  "res.empate": "Tie",
  "res.rondas": "Points by round: {puntos}",
  "res.especial": "Special",
  "res.competidores": "{n} competitors",
  "res.tatami": "Tatami {n}",
  "res.volverInicio": "← Home",
  "res.verResultados": "🏆 View results",

  // ── Master role / user management ──
  "rol.maestro": "Master",
  "admin.usuarios.filtro.maestros": "Masters",
  "admin.usuarios.club": "Club",
  "admin.usuarios.clubPh": "Master's club name",
  "admin.usuarios.clubReq": "A club is required for a master.",
  "admin.usuarios.puedeJuzgar": "Can also judge (assignable to a tatami)",
  "admin.usuarios.rolMaestroNota": "The master registers their students with the club you assign; the admin accepts or rejects.",
  "admin.usuarios.delegacionPh": "Master's delegation (city)",

  // ── Championship fields & status ──
  "camp.campos.fechaInicio": "Start date",
  "camp.campos.fechaFin": "End date",
  "camp.campos.lugar": "Venue / place",
  "camp.campos.ciudad": "City",
  "camp.campos.pais": "Country",
  "camp.campos.estado": "Status",
  "camp.campos.reglamento": "Rules",
  "camp.campos.reglamentoAyuda":
    "The whole championship is scored with them. They cannot be changed once it is created.",
  "camp.campos.artes": "Arts accepted",
  "camp.campos.artesAyuda":
    "Everyone competes under the same rules. For people from another art you choose the group when registering them.",
  "camp.artes.open": "Any (open)",
  "camp.campos.modalidades": "Disciplines",
  "camp.campos.modalidadesAyuda": "The ones being contested. You can change them later in “Generate brackets”.",
  "geo.selecciona": "— Select —",
  "geo.paisPrimero": "Choose a country first",
  "geo.otraCiudad": "Other city…",
  "geo.ciudadLibre": "Type the city",

  // ── Date picker (<CampoFecha>) ──
  "fecha.elegir": "Pick a date",
  "fecha.hoy": "Today",
  "fecha.borrar": "Clear",
  "fecha.mesAnterior": "Previous month",
  "fecha.mesSiguiente": "Next month",
  "fecha.cambiarVista": "Switch to years or months",
  "camp.estado.preparacion": "In preparation",
  "camp.estado.en_curso": "In progress",
  "camp.estado.finalizado": "Finished",
  "camp.estado.preparacionAyuda": "While in preparation, masters can submit registrations for your review.",

  // ── Registration requests (admin moderation) ──
  "camp.solicitudes.titulo": "Registration requests",
  "camp.solicitudes.pendientes": "{n} pending",
  "camp.solicitudes.vacio": "No pending requests.",
  "camp.solicitudes.solicitadoPor": "Requested by {nombre}",
  "camp.solicitudes.aceptar": "Accept",
  "camp.solicitudes.rechazar": "Reject",
  "camp.solicitudes.motivoPh": "Rejection reason (optional)",
  "camp.solicitudes.aceptada": "Registration accepted",
  "camp.solicitudes.rechazada": "Registration rejected",
  "camp.solicitudes.error": "Could not update the request",

  // ── Registration status ──
  "insc.estado.pendiente": "Pending",
  "insc.estado.aceptada": "Accepted",
  "insc.estado.rechazada": "Rejected",
  "insc.motivo": "Reason",

  // ── Club combobox ──
  "form.clubSelecc": "Select or type a club",
  "form.clubIndependiente": "Independent",
  "form.clubOtro": "Other…",
  "form.clubOtroPh": "Type the club name",
  "form.clubFijo": "Club assigned by your master",
  // ── Master's clubs (a master may run several dojangs) ──
  "form.clubes": "Clubs / dojangs",
  "form.clubesAyuda": "Add one or more",
  "form.clubesPrincipalAyuda": "The first one is the main club",
  "form.clubesPrincipal": "Main",
  "form.clubesHacerPrincipal": "Make main",
  "form.clubesQuitar": "Remove {club}",
  "form.clubesAgregar": "Add",
  "form.clubesOtroPh": "Add another club",
  "form.clubesElegirPh": "Pick an existing one or type a new one",
  "form.clubesExistentes": "Clubs already registered",
  "form.clubesNota": "Pick the club from the list so it is the same one that already exists; type it only if it is new.",
  "form.clubesRepetido": "{club} is already on the list.",
  "form.clubesTope": "At most {n} clubs per master.",
  "form.clubElegir": "Student's club",
  "form.clubElegirAyuda": "Pick which of your dojangs they belong to",
  "form.clubSinResultados": "No matches — choose “Other…” to type it",
  "form.delegacion": "Delegation (city)",
  "form.delegacionPh": "City of origin",
  "form.delegacionOtra": "Other delegation…",
  "form.paisAuto": "Country: {pais} (detected automatically)",
  // ── Delegation selector (country + city) ──
  "form.paisSelecc": "Type or pick a country",
  "form.paisSinResultados": "No matching countries",
  "form.delegacionCiudadSelecc": "Type or pick a city",
  "form.delegacionPaisPrimero": "Pick a country first",
  "form.ciudadSinResultados": "No matches — choose “Other city…” to type it",

  // ── Master panel ──
  "maestro.panel": "Master panel",
  "maestro.tuClub": "Your club",
  "maestro.tusClubes": "Your clubs",
  "maestro.sinClub": "Your administrator hasn't assigned you a club yet. Please ask them to set it.",
  "maestro.campeonatos": "Championships",
  "maestro.sinCampeonatos": "No championships available right now. When an administrator invites your club, their championships will show up here.",
  "maestro.inscribirAlumno": "Register student",
  "maestro.enviarSolicitud": "Send request",
  "maestro.enviando": "Sending…",
  "maestro.cerrado": "Registrations closed",
  "maestro.noPreparacion": "You can only register while the championship is in preparation.",
  "maestro.solicitudEnviada": "Request sent. The administrator will review it.",
  "maestro.errorEnviar": "Could not send the request",
  "maestro.misSolicitudes": "My requests",
  "maestro.sinSolicitudes": "You haven't sent any requests to this championship yet.",
  "maestro.misTatamis": "My tatamis (judge)",
  "maestro.cargando": "Loading…",
  "maestro.tuDelegacion": "Delegation",
  "maestro.sinDelegacion": "Your administrator hasn't assigned you a delegation yet.",
  "maestro.reenviar": "Correct and re-send",
  "maestro.reenviando": "Re-sending…",
  "maestro.reenvioOk": "Request re-sent. The administrator will review it.",
  "maestro.noEditar": "This request has already been sent and cannot be modified.",
  "maestro.tusAlumnos": "Your students",
  "maestro.cargandoAlumnos": "Looking up your students…",
  "maestro.buscarAlumno": "Search by name or ID number…",
  "maestro.sinCoincidencias": "None of your students match that.",
  "maestro.sinAlumnos": "You have no students on file yet. Register the first one below — from the next championship on you only have to pick them.",
  "maestro.primeraVez": "Competing for the first time",
  "maestro.fichaDeSiempre": "Their usual record",
  "maestro.elegirOtro": "Pick another",
  "maestro.yaInscrito": "Already registered",
  "maestro.deTuClub": "From your club in DINAMYT",
  "maestro.cuentaDinamyt": "With their DINAMYT account",
  "maestro.datosDeDinamyt": "Name, date of birth and gender come from their account. Enter the belt and weight for this championship.",
  "maestro.sinAccesoMembresias": "No access in Membresías",
  "maestro.miembrosSinCuenta": "Sign in with your DINAMYT account to pick people from your club without typing them.",
  "maestro.miembrosSinDinamyt": "Your club's people couldn't be loaded from DINAMYT. You can still register them by typing their details.",
  "maestro.soloElPeso": "Their details come from their record. Just enter the weight for THIS championship — the only thing that changes — and fix anything else if needed.",

  // ── Public championships section ──
  "menu.campeonatos": "Championships",
  "pub.camp.titulo": "Championships",
  "pub.camp.sub": "Public information · Register through your master",
  "pub.camp.cargando": "Loading championships…",
  "pub.camp.errorConexion": "Could not connect to the server.",
  "pub.camp.sinCampeonatos": "No championships published right now.",
  "pub.camp.contactaMaestro": "📩 Contact your master to register.",
  "pub.camp.fecha": "Date",
  "pub.camp.lugar": "Venue",
  "pub.camp.ciudad": "City",
  "pub.camp.pais": "Country",
  "pub.camp.inscritos": "Registered",
  "pub.camp.jueces": "Judges",
  "pub.camp.sinInscritos": "No accepted registrations yet.",
  "pub.camp.sinJueces": "No judges assigned yet.",
  "pub.camp.buscar": "Search by name or club…",
  "pub.camp.todosClubes": "All clubs",
  "pub.camp.todasModalidades": "All disciplines",
  "pub.camp.volver": "← Home",
  "pub.camp.boton": "🥋 View championships",

  // ── Full championship page (/campeonatos/:id) ──
  "pub.camp.abrir": "View championship",
  "pub.camp.volverLista": "← Championships",
  "pub.camp.cargandoFicha": "Loading championship…",
  "pub.camp.noEncontrado": "We couldn't find this championship. It may no longer be published.",
  "pub.camp.tab.info": "Information",
  "pub.camp.clubes": "Clubs",
  "pub.camp.tatamis": "Mats",
  "pub.camp.datosEvento": "Event details",
  "pub.camp.estado": "Status",
  "pub.camp.fechaPorConfirmar": "Date to be confirmed",
  "pub.camp.sinDato": "Not set",
  "pub.camp.modalidades": "Disciplines",
  "pub.camp.clubesAsistentes": "Attending clubs",
  "pub.camp.unCompetidor": "1 athlete",
  "pub.camp.nCompetidores": "{n} athletes",
  "pub.camp.sinTatamis": "No mats configured yet.",
  "pub.camp.tatamiInactivo": "Disabled",
  "pub.camp.verPantallaTatami": "📺 Open display",
  "pub.camp.filtrosAbrir": "▼ Filters & search",
  "pub.camp.filtrosCerrar": "▲ Hide filters",
  "pub.camp.mostrando": "Showing {n} of {total}",
  "pub.camp.sinCoincidencias": "Nobody matches the filter.",
  "pub.camp.sinTatami": "No mat assigned",
  "pub.camp.sinClub": "No club",
  "pub.camp.sinModalidades": "No disciplines",

  // El panel local de contingencia. `HONG`, `CHUNG` y `J1`…`J4` no se traducen:
  // son los nombres de las esquinas y los puestos de la mesa.
  "local.volver": "← Back",
  "local.panel": "Local panel",
  "local.avisoTitulo": "🛟 LOCAL FALLBACK PANEL — NO SERVER",
  "local.avisoTexto":
    "Everything is saved on this device only (it survives reloads), with the time of every entry. When the networked system comes back, read your log out to the control desk or re-enter the points the usual way.",
  "local.modo": "Mode:",
  "local.soy": "I am:",
  "local.porJuez":
    "Each judge ({roles}) keeps their own log on this device, separate per mode.",
  "local.misPuntos": "My points",
  "local.sinAnotaciones":
    "Nothing recorded yet. Every point you mark is saved here with its time.",
  "local.registro": "Local log ({n})",
  "local.deshacer": "↩ Undo last",
  "local.borrar": "Clear log",
  "local.borrarConfirmar": "✓ Yes, clear everything",
  "local.anotarNota": "Record a local score",
  "local.nombrePh": "Athlete's name",
  "local.notaPh": "Score (e.g. 8.50)",
  "local.guardarNota": "Save score",

  "err.reporteNoArchivo": "The server did not return a valid report file.",
  "err.reporteVacio": "The report came out empty. Try again.",
  "err.resultadosVacio": "The results file came out empty.",
  "err.importarResultados":
    "The file could not be imported. Is it a DINAMYT results export?",
  "err.accionRechazada": "Action rejected",
  "err.quitarSnapshot": "The snapshot could not be removed.",

  "imp.titulo": "Import results",
  "rep.publicarTitulo": "Publish online",
  "rep.publicarAyuda": "Downloads a .json file with the results so you can import it into the online site and publish them.",
  "imp.sub":
    "Upload the .json file exported from the local software (Reports → «Export results») to publish it on the public results page.",
  "imp.subir": "Upload results file",
  "imp.archivoAria": "Results .json file",
  "imp.importando": "Importing…",
  "imp.importar": "Import and publish",
  "imp.nResultados": "{n} result(s).",
  "imp.publicados": "Currently published",
  "imp.verPublica": "Open public page ↗",
  "imp.sinImportados": "No results imported yet.",
  "imp.quitar": "Remove",
  "imp.quitarConfirmar": "Remove the results for «{nombre}» from the public site?",
  "imp.quitado": "«{nombre}» removed from the public results.",
  "comun.selecciona": "— Select —",
  "tat.jc.descalificacion": "Direct disqualification",

  "rol.competidor": "Competitor",
  "menu.miPanel": "My panel",
  "mi.titulo": "My panel",
  "mi.error": "Your panel could not be loaded.",
  "mi.reintentar": "Try again",
  "mi.irConsola": "Go to my console",
  "mi.sinCuenta":
    "Your user doesn't come from a DINAMYT account, so no athlete record is linked to it. Sign in from the portal to see your history.",
  "mi.reclamar.titulo": "Find your athlete record",
  "mi.reclamar.ayuda":
    "If you've competed before —with your club or on your own— your record exists. Type your ID number and date of birth exactly as they were registered and we'll link it to your account: your whole history shows up.",
  "mi.reclamar.documento": "ID number",
  "mi.reclamar.fecha": "Date of birth",
  "mi.reclamar.boton": "Link my record",
  "mi.reclamar.buscando": "Searching…",
  "mi.reclamar.ok": "Done: your record is now linked to your account.",
  "mi.reclamar.error": "The record could not be linked.",
  "mi.reclamar.otra": "Do you also compete with another record? Link it",
  "mi.ficha.titulo": "Your record",
  "mi.fichas.titulo": "Your records",
  "mi.maestro": "Your master",
  "mi.stats.titulo": "Your numbers",
  "mi.stats.combates": "Bouts",
  "mi.stats.victorias": "Wins",
  "mi.stats.derrotas": "Losses",
  "mi.stats.oro": "Gold",
  "mi.stats.plata": "Silver",
  "mi.stats.bronce": "Bronze",
  "mi.stats.porAnio": "Medals by year",
  "mi.stats.porModalidad": "Medals by discipline",
  "mi.stats.sinConfirmar":
    "{n} of these come from unlinked brackets and were matched by your name: some may not be yours.",
  "mi.tipo.combate": "Sparring",
  "mi.tipo.figuras": "Forms",
  "mi.proximos.titulo": "Your upcoming championships",
  "mi.proximos.vacio": "You have no championships ahead.",
  "mi.insc.titulo": "Your registrations",
  "mi.insc.vacio": "You have no registrations yet.",
  "mi.insc.aceptada": "Accepted",
  "mi.insc.pendiente": "Pending review",
  "mi.insc.rechazada": "Rejected",
  "mi.insc.motivo": "Reason:",
  "mi.insc.porMaestro": "Registered by {nombre}",
  "mi.res.titulo": "Your results",
  "mi.res.vacio": "No results of yours yet.",
  "mi.res.puesto": "Place {n}",
  "mi.res.sinConfirmar": "Unconfirmed",
  "mi.res.sinConfirmarTitle": "Matched by your name in a bracket that isn't linked to your record.",
  "mi.sinFecha": "Date to be confirmed",
  "admin.usuarios.filtro.competidores": "Competitors",
  "admin.usuarios.masCompetidores": "+{n} competitors",
  "admin.usuarios.masCompetidoresTitle":
    "People who only compete enter their panel, not the console. They're hidden from the list so they don't bury the staff; search still finds them.",
  "comp.cuenta.enlazada": "Has account",
  "comp.cuenta.enlazadaTitle": "This record belongs to a DINAMYT account: its results show up in that person's panel.",
  "comp.cuenta.enlazar": "Link account",
  "comp.cuenta.desenlazar": "Unlink",
  "comp.cuenta.correo": "Their DINAMYT account email",
  "comp.cuenta.ayuda":
    "The person must have entered Championships once from the portal. Afterwards they'll see this record and its results in their panel.",
  "comp.cuenta.confirmarTitulo": "Unlink the account",
  "comp.cuenta.confirmarMensaje":
    "{nombre}'s record will no longer show in that person's panel. Their registrations and results are not touched.",
  "comp.cuenta.error": "The record link could not be changed.",
};

const DICCIONARIOS: Record<Idioma, Record<ClaveTexto, string>> = { es, en };

// ─── Context ─────────────────────────────────────────────────────────────────
/** Valores a interpolar en el texto: t("clave", { nombre: "Ana" }) reemplaza
 *  cada {nombre} del texto por "Ana". */
type ParamsTexto = Record<string, string | number>;

function interpolar(texto: string, params?: ParamsTexto): string {
  if (!params) return texto;
  let s = texto;
  for (const [k, v] of Object.entries(params)) {
    s = s.replaceAll(`{${k}}`, String(v));
  }
  return s;
}

interface I18nContextValue {
  idioma: Idioma;
  setIdioma: (i: Idioma) => void;
  t: (clave: ClaveTexto, params?: ParamsTexto) => string;
}

const I18nContext = createContext<I18nContextValue>({
  idioma: "es",
  setIdioma: () => {},
  t: (clave, params) => interpolar(es[clave], params),
});

export function I18nProvider({ children }: { children: React.ReactNode }) {
  // Arranca en "es" (igual que el HTML del servidor) y se sincroniza al
  // montar: así no hay desajuste de hidratación con el idioma guardado.
  const [idioma, setIdiomaState] = useState<Idioma>("es");

  useEffect(() => {
    let cancelled = false;
    queueMicrotask(() => {
      if (cancelled) return;
      // La cookie primero: trae lo que se acaba de elegir en OTRA de las
      // cuatro webs, y `localStorage` no puede saberlo.
      const compartido = idiomaDeLaCookie();
      if (compartido) {
        setIdiomaState(compartido);
        document.documentElement.lang = compartido;
        return;
      }
      try {
        const guardado = localStorage.getItem(STORAGE_KEY);
        if (guardado === "en") {
          setIdiomaState("en");
          document.documentElement.lang = "en";
        }
      } catch { /* */ }
    });
    return () => { cancelled = true; };
  }, []);

  function setIdioma(i: Idioma) {
    setIdiomaState(i);
    document.documentElement.lang = i;
    guardarIdiomaEnCookie(i);
    try {
      localStorage.setItem(STORAGE_KEY, i);
    } catch { /* modo incógnito: el idioma aplica solo a esta pestaña */ }
  }

  const t = (clave: ClaveTexto, params?: ParamsTexto) =>
    interpolar(DICCIONARIOS[idioma][clave] ?? es[clave] ?? clave, params);

  return (
    <I18nContext.Provider value={{ idioma, setIdioma, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  return useContext(I18nContext);
}
