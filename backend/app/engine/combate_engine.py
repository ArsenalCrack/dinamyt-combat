"""
Motor de Combate — Migración de server.js aplicarEvento() a Python.
Fuente de verdad del servidor: aplica eventos delta atómicamente al estado.

Los números y los nombres —jueces, tiempos, rondas, faltas y sus topes— los pone
el reglamento con el que se juega (app/reglamentos), que va en el propio estado.
"""

import copy
import time
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from .. import reglamentos

ACCIONES_MARCADOR = {
    "punto_juez",
    "deshacer_juez",
    "especial",
    "deshacer_arbitro",
    "kyonggo",
    "gamjeum",
    "set_num_jueces",
    "anular_entrada",
}

# Con la alerta de superioridad abierta el combate queda EN PAUSA: nada que
# altere marcador, faltas o cronómetro hasta que el JC la cierre
# (cerrar_alerta12). El JC sí puede declarar ganador o descalificar.
ACCIONES_BLOQUEADAS_DURANTE_ALERTA = {
    "punto_juez",
    "deshacer_juez",
    "especial",
    "deshacer_arbitro",
    "kyonggo",
    "gamjeum",
    "crono_start",
    "ronda",
    "set_num_jueces",
    "nombres",
    "anular_entrada",
}

# Con ganador ya declarado el combate está cerrado: solo se permite cerrarlo
# (Nuevo Combate / Reset) o reconocer el aviso. Todo lo que altere marcador,
# nombres o cronómetro queda bloqueado hasta entonces.
ACCIONES_BLOQUEADAS_TRAS_GANADOR = {
    "punto_juez",
    "deshacer_juez",
    "especial",
    "deshacer_arbitro",
    "kyonggo",
    "gamjeum",
    "crono_start",
    "ronda",
    "declarar_ganador",
    "descalificar",
    "set_num_jueces",
    "nombres",
    "anular_entrada",
}


# La mesa puede sumar lo que un juez apuntó sin conexión.
APLICA_REGISTRO_LOCAL = True


def _pts_validos(valor):
    """
    Valida los puntos que llegan del cliente. Un payload malformado (string,
    negativo, gigante) no debe tumbar el handler ni corromper el marcador.
    Retorna el valor como float, o None si no es un punto razonable.
    """
    try:
        pts = float(valor)
    except (TypeError, ValueError):
        return None
    if not (0 < pts <= 10):
        return None
    # Entero cuando lo es: evita "+2.0" en el log y en los reportes
    return int(pts) if pts == int(pts) else pts


def _reglas(estado):
    """Lo que dice de los combates el reglamento con el que se juega este."""
    return reglamentos.cargar(estado.get("reglamento"))["combate"]


def ronda_decisiva(estado):
    """La ronda en la que el primer punto decide. No todo reglamento la tiene."""
    return next((r for r in _reglas(estado)["rondas"] if r.get("decisiva")), {})


def estado_inicial(reglamento=None):
    """Un combate por empezar con ese reglamento (su id); sin decirlo, el de siempre."""
    reg = reglamentos.cargar(reglamento)
    reglas = reg["combate"]
    jueces = [f"j{i}" for i in range(1, reglas["jueces"]["maximo"] + 1)]
    return {
        "reglamento": reg["id"],
        "nombreHong": "Hong",
        "nombreChung": "Chung",
        "jueces": {j: {"hong": 0, "chung": 0} for j in jueces},
        "nombresJueces": {j: "" for j in jueces},
        "numJueces": reglas["jueces"]["defecto"],
        "arbHong": 0,
        "arbChung": 0,
        "historial": [],
        "kyongHong": 0,
        "kyongChung": 0,
        "faltasHong": 0,
        "faltasChung": 0,
        "segundos": reglas["duracion"],
        "segundosMax": reglas["duracion"],
        "activo": False,
        "log": [],
        "alerta12Lanzada": False,
        # Alerta de superioridad visible en todos los dispositivos hasta que
        # el Juez Central la cierre (accion cerrar_alerta12).
        "alerta12Data": None,
        # Igual con el aviso de descalificado (accion cerrar_derrota).
        "derrotaData": None,
        "ronda": reglas["rondas"][0]["id"],
        "oroResuelto": False,
        "oroPendienteAprobacion": False,
        "oroGanadorNombre": "",
        "oroGanadorColor": "",
        # El punto de oro NO se suma al marcador hasta que el JC lo apruebe:
        # aquí espera la entrada de historial lista para aplicarse.
        "oroPuntoPendiente": None,
        "oroPuntoDetalle": "",
        "ganadorManualColor": "",
        "ganadorManualMotivo": "",
        "ganadorPendienteCierre": False,
        "ganadorPendienteNombre": "",
        "ganadorPendienteColor": "",
        "ganadorPendienteMotivo": "",
    }


# El log conserva TODO el combate (de inicio a fin / guardado); se limpia con
# reset o nuevo combate. El tope alto es solo un seguro de memoria/payload.
MAX_LOG_ENTRADAS = 300


def _agregar_log(estado, txt, color):
    """Agrega una entrada al log del estado (ts = hora real, epoch ms)."""
    entrada = {"txt": txt, "color": color, "ts": int(time.time() * 1000)}
    # En combate, cada acción registra también el tiempo del cronómetro en ese
    # momento (y si corría o estaba en pausa): así los jueces ubican la acción
    # en el reloj del combate, no solo en la hora del día. Figuras no tiene
    # cronómetro ("segundos" no existe) y no lleva estos campos.
    if "segundos" in estado:
        entrada["crono"] = estado.get("segundos")
        entrada["cronoActivo"] = bool(estado.get("activo"))
    estado["log"].insert(0, entrada)
    if len(estado["log"]) > MAX_LOG_ENTRADAS:
        estado["log"] = estado["log"][:MAX_LOG_ENTRADAS]


def _momento_evento():
    """Timestamp real del evento para reportes y auditoria."""
    return datetime.now(timezone.utc).isoformat()


def _juez_meta_evento(ev, juez_fallback):
    """Metadata de juez inyectada por el socket para logs y reportes."""
    return {
        "juez_nombre": ev.get("juez_nombre"),
        "juez_email": ev.get("juez_email"),
        "juez_asignacion": ev.get("juez_asignacion") or juez_fallback,
        "juez_rol": ev.get("juez_rol") or juez_fallback,
        "juez_acceso": ev.get("juez_acceso"),
    }


def _juez_log_label(ev, juez_fallback):
    nombre = ev.get("juez_nombre") or juez_fallback
    email = ev.get("juez_email")
    asignacion = ev.get("juez_asignacion") or juez_fallback
    base = f"{asignacion}: {nombre}"
    return f"{base} <{email}>" if email else base


def _registrar_oro_pendiente(estado, entrada, color, detalle):
    """
    Punto de Oro: el punto queda EN ESPERA (sin tocar marcador ni historial)
    hasta que el Juez Central lo apruebe. Si lo rechaza, se descarta.
    """
    estado["oroResuelto"] = True
    estado["activo"] = False
    winner = estado["nombreHong"] if color == "hong" else estado["nombreChung"]
    estado["oroPendienteAprobacion"] = True
    estado["oroGanadorNombre"] = winner
    estado["oroGanadorColor"] = color
    estado["oroPuntoPendiente"] = entrada
    estado["oroPuntoDetalle"] = detalle
    _agregar_log(
        estado,
        f"🏆 {ronda_decisiva(estado)['es']} — {detalle} (sin sumar, pendiente aprobación JC)",
        "arb",
    )


def _proclamar(estado, nombre, color, motivo):
    """Deja el combate decidido, con el aviso abierto hasta que lo cierre el Juez Central."""
    estado["ganadorManualColor"] = color
    estado["ganadorManualMotivo"] = motivo
    estado["ganadorPendienteCierre"] = True
    estado["ganadorPendienteNombre"] = nombre
    estado["ganadorPendienteColor"] = color
    estado["ganadorPendienteMotivo"] = motivo


def _anotar_ganador(estado, nombre, motivo):
    voz = _reglas(estado)["voz_ganador"]
    _agregar_log(estado, f"🏆 {voz} — {nombre.upper()} GANA ({motivo})", "arb")


def _descalificar(estado, color_infractor, razon, ev,
                  broadcast_ganador_cb=None, broadcast_derrota_cb=None):
    """
    Descalificación automática por acumulación de faltas: el infractor
    pierde y el rival queda declarado ganador (mismo flujo que
    declarar_ganador, pendiente de cierre por el Juez Central).
    """
    perdedor = estado["nombreHong"] if color_infractor == "hong" else estado["nombreChung"]
    rival_color = "chung" if color_infractor == "hong" else "hong"
    winner = estado["nombreHong"] if rival_color == "hong" else estado["nombreChung"]
    motivo = f"Descalificación del oponente — {razon}"

    estado["activo"] = False
    estado["oroPendienteAprobacion"] = False
    estado["alerta12Data"] = None
    _proclamar(estado, winner, rival_color, motivo)
    estado["derrotaData"] = {"perdedor": perdedor, "razon": razon}
    estado["historial"].append({
        "juez": "arbitro",
        "color": rival_color,
        "pts": 0,
        "nombre": motivo,
        "esDecision": True,
        "tiempo": estado["segundos"],
        "ronda": estado["ronda"],
        "momento": _momento_evento(),
        **_juez_meta_evento(ev, "arbitro"),
    })
    _agregar_log(estado, f"🚫 DESCALIFICACIÓN — {perdedor.upper()} ({razon})", "arb")
    _anotar_ganador(estado, winner, motivo)
    if broadcast_derrota_cb:
        broadcast_derrota_cb(perdedor, razon)
    if broadcast_ganador_cb:
        broadcast_ganador_cb(winner, rival_color, motivo)


def _entrada_a_anular(estado, ev):
    """La posición en el historial de la entrada que anula la mesa, o None.

    No tiene que ser la última. La firma (juez/color/pts/momento) evita anular la
    entrada equivocada si el historial cambió entre que se mostró y se tocó.
    """
    firma = ev.get("firma") or {}
    try:
        idx = int(ev.get("idx"))
    except (TypeError, ValueError):
        return None
    if not (0 <= idx < len(estado["historial"])):
        return None
    h = estado["historial"][idx]
    if any(h.get(k) != firma.get(k) for k in ("juez", "color", "pts", "momento")):
        return None
    # Las decisiones (ganador/descalificación) no se anulan por aquí
    return None if h.get("esDecision") else idx


def _quitar_del_central(estado, h):
    """Deshace un apunte del Juez Central: sus puntos y, si es una falta, su cuenta."""
    lado = "Hong" if h["color"] == "hong" else "Chung"
    for marca, cuenta in (("esKyongGo", f"kyong{lado}"), ("esGamJeum", f"faltas{lado}")):
        if h.get(marca):
            estado[cuenta] = max(0, estado[cuenta] - 1)
    estado[f"arb{lado}"] -= h.get("pts", 0)


def verificar_superioridad_tecnica(estado):
    """Dispara una sola alerta cuando la diferencia llega a la del reglamento."""
    if estado.get("alerta12Lanzada"):
        return None
    # Con el combate ya decidido la alerta no aporta nada
    if estado.get("ganadorManualColor"):
        return None

    marcador = calcular_marcador(estado)
    total_hong = marcador["total_hong"]
    total_chung = marcador["total_chung"]
    diff = abs(total_hong - total_chung)
    if diff < _reglas(estado)["superioridad"]:
        return None

    lider = "Hong" if total_hong > total_chung else "Chung"
    estado["alerta12Lanzada"] = True
    _agregar_log(
        estado,
        f"[ALERTA] Superioridad técnica — {lider} lidera por {diff:.1f} puntos",
        "arb",
    )
    alerta = {
        "hong": f"{total_hong:.1f}",
        "chung": f"{total_chung:.1f}",
        "lider": lider,
        "diferencia": f"{diff:.1f}",
        "motivo": "Superioridad técnica",
    }
    # La alerta queda en el estado: visible para todos hasta que el JC la
    # cierre, y el combate se pausa (cronómetro detenido, acciones bloqueadas).
    estado["alerta12Data"] = alerta
    estado["activo"] = False
    return alerta


def accion_comun(estado, ev):
    """Lo que se hace igual con cualquier reglamento: jueces, nombres, reloj y avisos."""
    accion = ev.get("accion")

    if accion == "set_num_jueces":
        jueces = _reglas(estado)["jueces"]
        # Coerción defensiva: un payload no numérico no debe tumbar el handler
        try:
            n = int(ev.get("numJueces", jueces["defecto"]))
        except (TypeError, ValueError):
            n = estado.get("numJueces", jueces["defecto"])
        estado["numJueces"] = max(jueces["minimo"], min(jueces["maximo"], n))
        _agregar_log(estado, f"🔢 Réferis de esquina: {estado['numJueces']}", "arb")

    elif accion == "nombres":
        estado["nombreHong"] = str(ev.get("nombreHong") or "Hong")[:60]
        estado["nombreChung"] = str(ev.get("nombreChung") or "Chung")[:60]

    elif accion == "set_nombre_juez":
        juez = ev.get("juez")
        if juez and "nombresJueces" in estado and juez in estado["nombresJueces"]:
            estado["nombresJueces"][juez] = str(ev.get("nombre", ""))[:40]

    elif accion == "crono_start":
        # Con el tiempo en 0 no hay nada que correr: el JC debe resetear el
        # cronómetro (o cambiar la duración) antes de reanudar. Sin este
        # guard, PLAY en 0:00 registraba "KuMan" duplicados en el log.
        if estado.get("segundos", 0) > 0:
            estado["activo"] = True

    elif accion == "crono_pause":
        estado["activo"] = False

    elif accion == "crono_reset":
        estado["activo"] = False
        try:
            seg_max = int(ev.get("segundosMax") or 0)
        except (TypeError, ValueError):
            seg_max = 0
        if seg_max > 0:
            estado["segundosMax"] = max(10, min(3600, seg_max))
        estado["segundos"] = estado["segundosMax"]

    elif accion == "cerrar_derrota":
        # Deja a la vista el aviso del ganador, que se cierra aparte.
        estado["derrotaData"] = None

    elif accion == "cerrar_ganador":
        if estado.get("ganadorPendienteCierre"):
            estado["derrotaData"] = None
            estado["ganadorPendienteCierre"] = False
            estado["ganadorPendienteNombre"] = ""
            estado["ganadorPendienteColor"] = ""
            estado["ganadorPendienteMotivo"] = ""
            _agregar_log(estado, "Ganador reconocido por el Juez Central", "arb")


def aplicar_evento(estado, ev, broadcast_ganador_cb=None, broadcast_alerta_cb=None,
                   broadcast_derrota_cb=None):
    """
    Aplica un evento delta al estado del combate.
    Traducción directa de aplicarEvento() en server.js.

    Args:
        estado: dict con el estado actual del combate
        ev: dict con {accion: str, ...datos}
        broadcast_ganador_cb: callback(nombre, color) para emitir ganador en Punto de Oro
        broadcast_alerta_cb: callback(payload) para emitir Superioridad técnica
        broadcast_derrota_cb: callback(perdedor, razon) para la descalificación automática

    Returns:
        estado modificado
    """
    accion = ev.get("accion")

    # Combate cerrado: con ganador declarado solo proceden Reset / cierre.
    if estado.get("ganadorManualColor") and accion in ACCIONES_BLOQUEADAS_TRAS_GANADOR:
        return estado

    # Combate en pausa por alerta de superioridad: espera al Juez Central.
    if estado.get("alerta12Data") and accion in ACCIONES_BLOQUEADAS_DURANTE_ALERTA:
        return estado

    reglas = _reglas(estado)
    en_oro = estado["ronda"] == ronda_decisiva(estado).get("id")

    if accion == "punto_juez":
        juez = ev.get("juez")
        color = ev.get("color")
        pts = _pts_validos(ev.get("pts", 0))
        nombre = str(ev.get("nombre", ""))[:60]

        if pts is None or color not in ("hong", "chung"):
            return estado
        if en_oro and estado.get("oroResuelto"):
            return estado

        # Solo puntúan los jueces activos según numJueces (j3 no puede
        # puntuar en un combate configurado a 2 jueces).
        if juez and juez.startswith("j"):
            try:
                if int(juez[1:]) > int(estado.get("numJueces", reglas["jueces"]["defecto"])):
                    return estado
            except ValueError:
                return estado

        if juez in estado["jueces"]:
            entrada = {
                "juez": juez,
                "color": color,
                "pts": pts,
                "nombre": nombre,
                "tiempo": estado["segundos"],
                "ronda": estado["ronda"],
                "momento": _momento_evento(),
                **_juez_meta_evento(ev, juez),
            }

            # Punto de Oro: el punto queda pendiente, el JC decide si vale
            if en_oro:
                detalle = f"{nombre} +{pts} · {_juez_log_label(ev, juez)}"
                _registrar_oro_pendiente(estado, entrada, color, detalle)
                return estado

            estado["jueces"][juez][color] += pts
            estado["historial"].append(entrada)
            emoji = "🔴" if color == "hong" else "🔵"
            _agregar_log(estado, f"{emoji} {nombre} +{pts} · {_juez_log_label(ev, juez)}", color)

    elif accion == "anular_entrada":
        idx = _entrada_a_anular(estado, ev)
        if idx is None:
            return estado
        h = estado["historial"][idx]
        color = h.get("color")
        if color not in ("hong", "chung"):
            return estado
        if h.get("esKyongGo") or h.get("esGamJeum") or h.get("esEspecial"):
            _quitar_del_central(estado, h)
        elif h.get("juez") in estado["jueces"]:
            estado["jueces"][h["juez"]][color] -= h.get("pts", 0)
        else:
            return estado
        estado["historial"].pop(idx)
        emoji = "🔴" if color == "hong" else "🔵"
        _agregar_log(
            estado,
            f"{emoji} ⛔ ANULADO por el JC: {h.get('nombre', '')} "
            f"({h.get('pts', 0):+g}) de {_juez_log_label(h, h.get('juez', '-'))}",
            "arb",
        )

    elif accion == "deshacer_juez":
        juez = ev.get("juez")
        color = ev.get("color")
        # Buscar la última entrada del juez en el historial. Si el evento trae
        # color (los botones de deshacer son por columna Hong/Chung), SOLO se
        # deshace un punto de ese color: sin este filtro, deshacer en la
        # columna Hong podía borrar el último punto dado a Chung.
        for i in range(len(estado["historial"]) - 1, -1, -1):
            h = estado["historial"][i]
            if h.get("juez") == juez and (not color or h.get("color") == color):
                estado["jueces"][h["juez"]][h["color"]] -= h["pts"]
                estado["historial"].pop(i)
                _agregar_log(estado, f"↩ Deshacer {juez}" + (f" ({color})" if color else ""), "arb")
                break

    elif accion == "especial":
        color = ev.get("color")
        pts = _pts_validos(ev.get("pts", 0))
        nombre = str(ev.get("nombre", ""))[:60]

        if pts is None or color not in ("hong", "chung"):
            return estado
        if en_oro and estado.get("oroResuelto"):
            return estado

        entrada = {
            "juez": "arbitro",
            "color": color,
            "pts": pts,
            "nombre": nombre,
            "esEspecial": True,
            "tiempo": estado["segundos"],
            "ronda": estado["ronda"],
            "momento": _momento_evento(),
            **_juez_meta_evento(ev, "arbitro"),
        }

        # Punto de Oro con especiales: también espera aprobación
        if en_oro:
            detalle = f"⭐ {nombre} +{pts} · {_juez_log_label(ev, 'arbitro')}"
            _registrar_oro_pendiente(estado, entrada, color, detalle)
            return estado

        if color == "hong":
            estado["arbHong"] += pts
        else:
            estado["arbChung"] += pts

        estado["historial"].append(entrada)
        emoji = "🔴" if color == "hong" else "🔵"
        _agregar_log(estado, f"{emoji} ⭐ {nombre} +{pts} · {_juez_log_label(ev, 'arbitro')}", color)

    elif accion == "deshacer_arbitro":
        color = ev.get("color")
        for i in range(len(estado["historial"]) - 1, -1, -1):
            h = estado["historial"][i]
            if h.get("juez") == "arbitro" and h.get("color") == color:
                _quitar_del_central(estado, h)
                estado["historial"].pop(i)
                _agregar_log(estado, f"↩ Deshacer árbitro: {color}", "arb")
                break

    elif accion in ("kyonggo", "gamjeum"):
        falta = reglas["faltas"][accion]
        nombre, resta = falta["nombre"], f"−{falta['resta']:g}"
        color = "hong" if ev.get("color") == "hong" else "chung"
        lado = color.capitalize()
        cuenta = f"kyong{lado}" if accion == "kyonggo" else f"faltas{lado}"
        estado[cuenta] += 1
        n = estado[cuenta]
        estado[f"arb{lado}"] -= falta["resta"]
        # La advertencia y la falta se escriben distinto en el acta y en el registro.
        if accion == "kyonggo":
            marca, apunte = "esKyongGo", f"{nombre} #{n} ({resta})"
            registro = f"{nombre} #{n} {resta} — {lado}"
            razon = f"{falta['maximo']} advertencias ({nombre})"
        else:
            marca, apunte = "esGamJeum", f"{nombre} #{n}"
            registro = f"{nombre} {resta}"
            razon = f"{falta['maximo']} {nombre}"
        estado["historial"].append({
            "juez": "arbitro",
            "color": color,
            "nombre": apunte,
            "pts": -falta["resta"],
            marca: True,
            "tiempo": estado["segundos"],
            "ronda": estado["ronda"],
            "momento": _momento_evento(),
            **_juez_meta_evento(ev, "arbitro"),
        })
        emoji = "🔴" if color == "hong" else "🔵"
        _agregar_log(estado, f"{emoji} {registro} · {_juez_log_label(ev, 'arbitro')}", color)
        if n >= falta["maximo"]:
            _descalificar(estado, color, razon, ev, broadcast_ganador_cb, broadcast_derrota_cb)

    elif accion == "crono_seg":
        try:
            seg = int(ev.get("segundos", estado["segundos"]))
        except (TypeError, ValueError):
            seg = estado["segundos"]
        estado["segundos"] = max(0, min(int(estado.get("segundosMax", 3600)), seg))
        estado["activo"] = bool(ev.get("activo", estado["activo"]))

    elif accion == "ronda":
        estado["ronda"] = ev.get("ronda", reglas["rondas"][0]["id"])
        _agregar_log(estado, f"🔢 Ronda: {estado['ronda']}", "arb")

    elif accion == "aprobar_oro":
        # El Juez Central confirma: AHORA se suma el punto y se da el ganador
        if estado.get("oroPendienteAprobacion"):
            oro = ronda_decisiva(estado)["es"]
            pendiente = estado.get("oroPuntoPendiente")
            if pendiente:
                if pendiente.get("esEspecial"):
                    if pendiente.get("color") == "hong":
                        estado["arbHong"] += pendiente.get("pts", 0)
                    else:
                        estado["arbChung"] += pendiente.get("pts", 0)
                elif pendiente.get("juez") in estado["jueces"]:
                    estado["jueces"][pendiente["juez"]][pendiente["color"]] += pendiente.get("pts", 0)
                estado["historial"].append(pendiente)
                emoji = "🔴" if pendiente.get("color") == "hong" else "🔵"
                _agregar_log(
                    estado,
                    f"{emoji} {pendiente.get('nombre', '')} +{pendiente.get('pts', 0)} ({oro} aprobado)",
                    pendiente.get("color", "arb"),
                )
            estado["oroPuntoPendiente"] = None
            estado["oroPuntoDetalle"] = ""
            estado["oroPendienteAprobacion"] = False
            estado["alerta12Data"] = None
            winner = estado.get("oroGanadorNombre", "")
            color = estado.get("oroGanadorColor", "")
            _proclamar(estado, winner, color, oro)
            _anotar_ganador(estado, winner, oro)
            if broadcast_ganador_cb:
                broadcast_ganador_cb(winner, color)

    elif accion == "declarar_ganador":
        color = ev.get("color")
        if color in ("hong", "chung"):
            winner = estado["nombreHong"] if color == "hong" else estado["nombreChung"]
            motivo = str(ev.get("motivo") or "Decisión del Juez Central").strip()[:80]
            estado["alerta12Data"] = None
            _proclamar(estado, winner, color, motivo)
            estado["activo"] = False
            estado["oroPendienteAprobacion"] = False
            estado["historial"].append({
                "juez": "arbitro",
                "color": color,
                "pts": 0,
                "nombre": motivo,
                "esDecision": True,
                "tiempo": estado["segundos"],
                "ronda": estado["ronda"],
                "momento": _momento_evento(),
                **_juez_meta_evento(ev, "arbitro"),
            })
            _anotar_ganador(estado, winner, motivo)
            if broadcast_ganador_cb:
                broadcast_ganador_cb(winner, color, motivo)

    elif accion == "cerrar_alerta12":
        # Solo el Juez Central retira la alerta de superioridad (gate en
        # socket). Con reanudar=True el combate continúa de inmediato
        # (el cronómetro vuelve a correr).
        if estado.get("alerta12Data"):
            estado["alerta12Data"] = None
            if ev.get("reanudar"):
                estado["activo"] = True
                _agregar_log(estado, "▶ Superioridad evaluada — el JC reanuda el combate", "arb")
            else:
                _agregar_log(estado, "Alerta de superioridad cerrada por el JC", "arb")

    elif accion == "descalificar":
        # Descalificación directa del Juez Central (ej: no presentación,
        # conducta antideportiva). El rival queda como ganador.
        color = ev.get("color")
        if color in ("hong", "chung"):
            razon = str(ev.get("razon") or "Decisión del Juez Central").strip()[:80]
            _descalificar(estado, color, razon, ev,
                          broadcast_ganador_cb, broadcast_derrota_cb)

    elif accion == "rechazar_oro":
        # El punto pendiente se descarta sin haber tocado el marcador
        # y el combate continúa.
        if estado.get("oroPendienteAprobacion"):
            estado["oroPendienteAprobacion"] = False
            estado["oroResuelto"] = False
            estado["oroGanadorNombre"] = ""
            estado["oroGanadorColor"] = ""
            estado["oroPuntoPendiente"] = None
            estado["oroPuntoDetalle"] = ""
            _agregar_log(estado, f"{ronda_decisiva(estado)['es']} rechazado por el JC — descartado, el combate continúa", "arb")

    elif accion == "reset":
        seg_max = estado["segundosMax"]
        nuevo = estado_inicial(estado.get("reglamento"))
        estado.update(nuevo)
        estado["segundosMax"] = seg_max
        estado["segundos"] = seg_max
        estado["oroResuelto"] = False
        _agregar_log(estado, "↺ Reset", "arb")

    else:
        accion_comun(estado, ev)

    if accion in ACCIONES_MARCADOR:
        alerta = verificar_superioridad_tecnica(estado)
        if alerta and broadcast_alerta_cb:
            broadcast_alerta_cb(alerta)

    # Limitar historial a 200 entradas
    if len(estado["historial"]) > 200:
        estado["historial"] = estado["historial"][-200:]

    return estado


def fin_del_tiempo(estado):
    """El reloj llegó a cero: lo que sigue lo decide el Juez Central."""
    _agregar_log(estado, "[TIEMPO] KuMan — Fin del tiempo", "arb")


def falta_para_guardar(_estado):
    """Un combate se puede guardar en cualquier momento: gana quien va por delante."""
    return None


def ganador_de(snapshot):
    """Quién gana un combate: el que declaró el Juez Central o el que va por delante."""
    hong, chung = snapshot["marcador_hong"], snapshot["marcador_chung"]
    return snapshot["ganador_manual"] or (
        "hong" if hong > chung else "chung" if chung > hong else "empate"
    )


def _como_en_pantalla(puntos):
    """Un decimal, redondeado igual que el marcador de la pantalla (`toFixed`).

    Con cuatro jueces hay cuartos de punto, y `round()` los lleva al par: un
    2,25 se veía 2,3 y quedaba 2,2 en el acta.
    """
    return float(Decimal(puntos).quantize(Decimal("0.1"), ROUND_HALF_UP))


def calcular_marcador(estado):
    """Calcula los marcadores finales del combate, tal como se ven en pantalla."""
    n = estado.get("numJueces") or _reglas(estado)["jueces"]["defecto"]
    # Solo cuentan los jueces activos: la suma y el divisor deben coincidir.
    jueces_activos = [f"j{i}" for i in range(1, n + 1)]

    esq_hong = sum(
        estado["jueces"].get(j, {}).get("hong", 0) for j in jueces_activos
    ) / n
    esq_chung = sum(
        estado["jueces"].get(j, {}).get("chung", 0) for j in jueces_activos
    ) / n

    total_hong = esq_hong + estado["arbHong"]
    total_chung = esq_chung + estado["arbChung"]

    return {
        "esq_hong": _como_en_pantalla(esq_hong),
        "esq_chung": _como_en_pantalla(esq_chung),
        "total_hong": _como_en_pantalla(total_hong),
        "total_chung": _como_en_pantalla(total_chung),
    }


def guardar_combate_snapshot(estado):
    """Crea un snapshot del combate actual para guardar en la base de datos."""
    marcador = calcular_marcador(estado)

    return {
        "nombre_hong": estado["nombreHong"],
        "nombre_chung": estado["nombreChung"],
        "marcador_hong": marcador["total_hong"],
        "marcador_chung": marcador["total_chung"],
        "esq_hong": marcador["esq_hong"],
        "esq_chung": marcador["esq_chung"],
        "arb_hong": estado["arbHong"],
        "arb_chung": estado["arbChung"],
        "kyong_hong": estado["kyongHong"],
        "kyong_chung": estado["kyongChung"],
        "faltas_hong": estado["faltasHong"],
        "faltas_chung": estado["faltasChung"],
        "num_jueces": estado["numJueces"],
        "duracion_segundos": estado["segundosMax"],
        "ronda_final": estado["ronda"],
        "historial_completo": copy.deepcopy(estado["historial"]),
        "jueces_detalle": {
            "jueces": copy.deepcopy(estado["jueces"]),
            "nombres": copy.deepcopy(estado.get("nombresJueces", {})),
            # Log completo del combate con hora real de cada acción
            "log": copy.deepcopy(estado.get("log", [])),
            "resultado": {
                "ganador_manual": estado.get("ganadorManualColor") or None,
                "motivo": estado.get("ganadorManualMotivo") or None,
            },
        },
        "ganador_manual": estado.get("ganadorManualColor") or None,
        "motivo_ganador": estado.get("ganadorManualMotivo") or None,
    }
