"""
Motor de combate por rondas: gana quien se lleva `gana_con` de ellas.

Es el del taekwondo al mejor de tres. Los números y los nombres los pone el
reglamento (app/reglamentos); aquí está cómo se juega con ellos:

- Un punto es de varios jueces: cuenta cuando `coinciden.jueces` marcan el mismo
  lado y el mismo valor con menos de `coinciden.margen_ms` de diferencia.
- El marcador sale del historial, así que anular algo es quitarlo de ahí.
- La ronda se para sola (tiempo, diferencia o faltas), pero la cierra el Juez
  Central: un golpe del último segundo todavía cuenta.

`fase` dice en qué va: «ronda», «cierre» (parada y sin cerrar) o «descanso».
"""

import copy
import time

from .. import reglamentos
from .combate_engine import (
    _agregar_log,
    _entrada_a_anular,
    _momento_evento,
    _proclamar,
    _reglas,
    accion_comun,
)

LADOS = ("hong", "chung")
RIVAL = {"hong": "chung", "chung": "hong"}
EMOJI = {"hong": "🔴", "chung": "🔵"}

# Con el combate decidido solo se puede guardar, descartar o reabrir.
ACCIONES_BLOQUEADAS_TRAS_GANADOR = {
    "punto_juez",
    "punto_corregido",
    "gamjeum",
    "anular_entrada",
    "acabar_ronda",
    "seguir_ronda",
    "cerrar_ronda",
    "saltar_descanso",
    "declarar_ganador",
    "crono_start",
    "crono_reset",
    "set_num_jueces",
    "nombres",
}

# Lo que un juez apuntó sin conexión no suma: un punto es de dos. La mesa lo lee.
APLICA_REGISTRO_LOCAL = False

# Los toques que se recuerdan: los que aún pueden coincidir y los últimos que no
# coincidieron, para que el Juez Central los vea.
MAX_TOQUES = 40
# Hasta cuánto puede tardar en llegar un toque. Con tope, para que uno perdido no
# acabe coincidiendo con una jugada muy anterior.
MAX_RETRASO_MS = 10_000

SIN_GANADOR = {
    "ganadorManualColor": "",
    "ganadorManualMotivo": "",
    "ganadorPor": "",
    "ganadorPendienteCierre": False,
    "ganadorPendienteNombre": "",
    "ganadorPendienteColor": "",
    "ganadorPendienteMotivo": "",
    "derrotaData": None,
}


def estado_inicial(reglamento=None):
    """Un combate por empezar con ese reglamento (su id)."""
    reg = reglamentos.cargar(reglamento)
    reglas = reg["combate"]
    estado = {
        "reglamento": reg["id"],
        "nombreHong": "Hong",
        "nombreChung": "Chung",
        "nombresJueces": {f"j{i}": "" for i in range(1, reglas["jueces"]["maximo"] + 1)},
        "numJueces": reglas["jueces"]["defecto"],
        "historial": [],
        "log": [],
        "segundos": reglas["duracion"],
        "segundosMax": reglas["duracion"],
        "activo": False,
        "ronda": reglas["rondas"][0]["id"],
        "fase": "ronda",
        # Hasta que el reloj arranca por primera vez, los toques son de prueba.
        "empezada": False,
        # Con la ronda parada: por qué, y quién se la lleva si se cierra así.
        "cierre": None,
        # El Juez Central dijo que esta ronda sigue pese a la diferencia.
        "seguirConDiferencia": False,
        "rondas": [],
        "toques": [],
        **SIN_GANADOR,
    }
    _al_dia(estado)
    return estado


# ══════════════════════════════════════════
#  LO QUE SALE DEL HISTORIAL
# ══════════════════════════════════════════

def _de_la_ronda(estado):
    """Los puntos y las faltas de la ronda abierta."""
    return [h for h in estado["historial"]
            if h["ronda"] == estado["ronda"] and not h.get("esDecision")]


def _cuentas(estado):
    """Puntos, puntos con giro y faltas de cada lado en la ronda abierta."""
    cuentas = {lado: {"puntos": 0, "giro": 0, "faltas": 0} for lado in LADOS}
    for h in _de_la_ronda(estado):
        cuentas[h["color"]]["puntos"] += h["pts"]
        if h.get("giro"):
            cuentas[h["color"]]["giro"] += h["pts"]
        if h.get("esGamJeum"):
            cuentas[h["infractor"]]["faltas"] += 1
    return cuentas


def _gana_la_ronda(estado):
    """Quién se lleva la ronda tal como está, y por qué. Sin lado, lo dicen los jueces."""
    maximo = _reglas(estado)["faltas"]["gamjeum"]["maximo"]
    faltas = dict.fromkeys(LADOS, 0)
    for h in _de_la_ronda(estado):
        if h.get("esGamJeum"):
            faltas[h["infractor"]] += 1
            if faltas[h["infractor"]] == maximo:
                return RIVAL[h["infractor"]], "faltas"
    for por in ("puntos", "giro"):
        hong, chung = (estado["cuentas"][lado][por] for lado in LADOS)
        if hong != chung:
            return ("hong" if hong > chung else "chung"), por
    return None, "jueces"


def _motivo_para_parar(estado):
    """Lo que en el marcador obliga a parar la ronda, o None."""
    reglas = _reglas(estado)
    hong, chung = (estado["cuentas"][lado] for lado in LADOS)
    if max(hong["faltas"], chung["faltas"]) >= reglas["faltas"]["gamjeum"]["maximo"]:
        return "faltas"
    diferencia = abs(hong["puntos"] - chung["puntos"])
    if diferencia >= reglas["superioridad"] and not estado["seguirConDiferencia"]:
        return "diferencia"
    return None


def _al_dia(estado):
    """Recalcula lo que sale del historial, y para la ronda o la devuelve si toca."""
    estado["cuentas"] = _cuentas(estado)
    estado["ganadas"] = {
        lado: sum(r["ganador"] == lado for r in estado["rondas"]) for lado in LADOS
    }
    cierre = estado["cierre"]
    if not estado["ganadorManualColor"]:
        motivo = _motivo_para_parar(estado)
        if estado["fase"] == "ronda" and motivo:
            _parar(estado, motivo)
        elif cierre and cierre["motivo"] in ("diferencia", "faltas"):
            if motivo:
                cierre["motivo"] = motivo
            else:
                # Se anuló lo que la paró: sigue, con el reloj quieto.
                _seguir(estado)
    if estado["cierre"]:
        ganador, por = _gana_la_ronda(estado)
        estado["cierre"].update(ganador=ganador, por=por)


# ══════════════════════════════════════════
#  APUNTAR
# ══════════════════════════════════════════

def _ahora_ms():
    return int(time.time() * 1000)


def _cuando(ev):
    """
    A qué hora pulsó el juez, en el reloj del servidor (`on_hora` del canal): así dos
    que marcaron a la vez coinciden aunque a uno le tarde la red. Sin decirlo, ahora.
    """
    ahora = _ahora_ms()
    try:
        return max(ahora - MAX_RETRASO_MS, min(ahora, int(ev.get("pulsado"))))
    except (TypeError, ValueError, OverflowError):
        return ahora


def _nombre(estado, lado):
    return estado[f"nombre{lado.capitalize()}"]


def _ronda(estado):
    return next(r for r in _reglas(estado)["rondas"] if r["id"] == estado["ronda"])


def _tecnica(estado, ev):
    """Lo que vale esos puntos en el reglamento. Con otros, nada."""
    return next((p for p in _reglas(estado)["puntos_esquina"] if p["pts"] == ev.get("pts")), None)


def _firma(ev, rol):
    """Quién lo hizo. Sin su correo: el historial y el registro los ve el público."""
    asignacion = ev.get("juez_asignacion") or rol
    return {
        "juez_nombre": ev.get("juez_nombre") or asignacion,
        "juez_asignacion": asignacion,
        "juez_rol": rol,
        "juez_acceso": ev.get("juez_acceso"),
    }


def _firma_conjunta(toque):
    """La de todos los jueces que marcaron lo mismo."""
    firmas = [toque["jueces"][j] for j in sorted(toque["jueces"])]
    return {
        "jueces": sorted(toque["jueces"]),
        **{k: ", ".join(f[k] for f in firmas)
           for k in ("juez_nombre", "juez_asignacion", "juez_rol")},
    }


def _central(ev):
    return {"juez": "arbitro", **_firma(ev, "arbitro")}


def _apuntar(estado, color, pts, nombre, **mas):
    """Añade una entrada al historial de la ronda abierta."""
    estado["historial"].append({
        "color": color,
        "pts": pts,
        "nombre": nombre,
        "tiempo": estado["segundos"],
        "ronda": estado["ronda"],
        "momento": _momento_evento(),
        **mas,
    })


# ══════════════════════════════════════════
#  PUNTOS Y FALTAS
# ══════════════════════════════════════════

def _punto_juez(estado, ev):
    juez, color, tecnica = ev.get("juez"), ev.get("color"), _tecnica(estado, ev)
    activos = [f"j{i}" for i in range(1, estado["numJueces"] + 1)]
    if not tecnica or color not in LADOS or juez not in activos or estado["fase"] == "descanso":
        return

    coinciden, ts = _reglas(estado)["coinciden"], _cuando(ev)
    jugada = {"ronda": estado["ronda"], "color": color, "pts": tecnica["pts"]}
    # El más antiguo que le falte: así dos patadas seguidas son dos puntos.
    toque = next(
        (t for t in estado["toques"]
         if jugada.items() <= t.items() and juez not in t["jueces"]
         and abs(ts - t["ts"]) <= coinciden["margen_ms"]),
        None,
    )
    if not toque:
        ultimo = estado["toques"][-1]["id"] if estado["toques"] else 0
        toque = {"id": ultimo + 1, **jugada, "ts": ts, "tiempo": estado["segundos"],
                 "jueces": {}, "vale": False}
        estado["toques"] = [*estado["toques"], toque][-MAX_TOQUES:]
    toque["jueces"][juez] = _firma(ev, juez)

    if toque["vale"]:
        # Un juez más lo confirma: no suma otra vez, pero queda su nombre.
        for h in _de_la_ronda(estado):
            if h.get("toque") == toque["id"]:
                h.update(_firma_conjunta(toque))
        return
    if len(toque["jueces"]) < min(coinciden["jueces"], estado["numJueces"]):
        return
    toque["vale"] = True
    if not estado["empezada"]:
        return
    firma = _firma_conjunta(toque)
    _apuntar(
        estado, color, tecnica["pts"], tecnica["es"], juez="esquinas", toque=toque["id"],
        giro=bool(tecnica.get("giro")), **{**firma, "tiempo": toque["tiempo"]},
    )
    _agregar_log(
        estado, f"{EMOJI[color]} {tecnica['es']} +{tecnica['pts']} · {firma['juez_asignacion']}", color
    )


def _punto_corregido(estado, ev):
    """Un punto que añade el Juez Central tras reunirse con los jueces."""
    color, tecnica = ev.get("color"), _tecnica(estado, ev)
    if not tecnica or color not in LADOS or not estado["empezada"]:
        return
    _apuntar(estado, color, tecnica["pts"], tecnica["es"], esCorreccion=True,
             giro=bool(tecnica.get("giro")), **_central(ev))
    _agregar_log(
        estado, f"{EMOJI[color]} {tecnica['es']} +{tecnica['pts']} · corrección del Juez Central", color
    )


def _gamjeum(estado, ev):
    """La falta suma al rival. En el descanso va a la ronda que viene."""
    infractor = ev.get("color")
    if infractor not in LADOS:
        return
    falta = _reglas(estado)["faltas"]["gamjeum"]
    rival = RIVAL[infractor]
    al_final = (ev.get("final") and estado["fase"] != "descanso"
                and estado["segundos"] <= falta["final_segundos"])
    pts = falta["al_rival_final" if al_final else "al_rival"]
    nombre = f"{falta['nombre']} #{estado['cuentas'][infractor]['faltas'] + 1}"
    _apuntar(estado, rival, pts, f"{nombre} · {infractor.capitalize()}",
             esGamJeum=True, infractor=infractor, **_central(ev))
    _agregar_log(
        estado, f"{EMOJI[infractor]} {nombre} — {infractor.capitalize()} (+{pts} {rival.capitalize()})",
        infractor,
    )


def _anular_entrada(estado, ev):
    idx = _entrada_a_anular(estado, ev)
    # Una ronda cerrada se reabre antes de tocar sus puntos.
    if idx is None or estado["historial"][idx]["ronda"] != estado["ronda"]:
        return
    h = estado["historial"].pop(idx)
    _agregar_log(
        estado,
        f"{EMOJI[h['color']]} ⛔ ANULADO por el JC: {h['nombre']} ({h['pts']:+g}) de {h['juez_asignacion']}",
        "arb",
    )


# ══════════════════════════════════════════
#  RONDAS
# ══════════════════════════════════════════

def _parar(estado, motivo):
    """Para la ronda y la deja por cerrar."""
    reglas = _reglas(estado)
    falta = reglas["faltas"]["gamjeum"]
    texto = {
        "tiempo": "fin del tiempo",
        "diferencia": f"{reglas['superioridad']} puntos de diferencia",
        "faltas": f"{falta['maximo']} {falta['nombre']}",
        "central": "la para el Juez Central",
    }[motivo]
    estado.update(fase="cierre", activo=False, cierre={"motivo": motivo})
    _agregar_log(estado, f"⏹ {_ronda(estado)['es']}: {texto}", "arb")


def _seguir(estado):
    estado.update(fase="ronda", cierre=None)
    _agregar_log(estado, f"▶ {_ronda(estado)['es']}: sigue", "arb")


def _acabar_ronda(estado, _ev):
    if estado["fase"] == "ronda" and estado["empezada"]:
        _parar(estado, "central")


def _seguir_ronda(estado, _ev):
    """Sigue una ronda parada por la diferencia o por el Juez Central."""
    if estado["fase"] == "cierre" and estado["cierre"]["motivo"] in ("diferencia", "central"):
        if estado["cierre"]["motivo"] == "diferencia":
            estado["seguirConDiferencia"] = True
        _seguir(estado)
        estado["activo"] = True


def _cerrar_ronda(estado, ev):
    """La cierra el Juez Central. Si está empatada, con el lado que señalan los jueces."""
    if estado["fase"] != "cierre":
        return
    reglas, cierre, cuentas = _reglas(estado), estado["cierre"], estado["cuentas"]
    ganador = cierre["ganador"] or ev.get("color")
    if ganador not in LADOS:
        return
    falta = reglas["faltas"]["gamjeum"]
    por = {
        "puntos": "",
        "giro": " (por los puntos con giro)",
        "jueces": " (por decisión de los jueces)",
        "faltas": f" ({RIVAL[ganador].capitalize()} llegó a {falta['maximo']} {falta['nombre']})",
    }[cierre["por"]]
    texto = f"{_ronda(estado)['es']}: {cuentas['hong']['puntos']}–{cuentas['chung']['puntos']}{por}"
    estado["rondas"].append({
        "id": estado["ronda"],
        "ganador": ganador,
        "por": cierre["por"],
        "motivo": cierre["motivo"],
        "cuentas": cuentas,
        "segundos": estado["segundos"],
        "seguirConDiferencia": estado["seguirConDiferencia"],
    })
    _apuntar(estado, ganador, 0, texto, esDecision=True, esRonda=True, **_central(ev))
    _agregar_log(estado, f"{EMOJI[ganador]} {texto} · la gana {_nombre(estado, ganador)}", ganador)

    if sum(r["ganador"] == ganador for r in estado["rondas"]) == reglas["gana_con"]:
        _decidir(estado, ev, ganador, next(d for d in reglas["decisiones"] if d.get("por_rondas")))
        return
    # El descanso corre solo, con la siguiente ronda ya puesta.
    estado.update(
        ronda=reglas["rondas"][len(estado["rondas"])]["id"], fase="descanso", cierre=None,
        empezada=False, seguirConDiferencia=False, segundos=reglas["descanso"], activo=True,
    )


def _preparar_ronda(estado):
    estado.update(fase="ronda", segundos=estado["segundosMax"], activo=False)
    _agregar_log(estado, f"🔢 {_ronda(estado)['es']}: lista para empezar", "arb")


def _saltar_descanso(estado, _ev):
    if estado["fase"] == "descanso":
        _preparar_ronda(estado)


def fin_del_tiempo(estado):
    """El reloj llegó a cero: la ronda queda por cerrar, o acaba el descanso."""
    if estado["fase"] == "ronda":
        _parar(estado, "tiempo")
    elif estado["fase"] == "descanso":
        _preparar_ronda(estado)
    _al_dia(estado)


# ══════════════════════════════════════════
#  GANADOR
# ══════════════════════════════════════════

def _decidir(estado, ev, color, decision):
    """Da el combate a ese lado."""
    nombre, motivo = _nombre(estado, color), decision["es"]
    _proclamar(estado, nombre, color, motivo)
    estado.update(ganadorPor=decision["id"], activo=False)
    if decision.get("descalifica"):
        estado["derrotaData"] = {"perdedor": _nombre(estado, RIVAL[color]), "razon": motivo}
    _apuntar(estado, color, 0, motivo, esDecision=True, **_central(ev))
    _agregar_log(estado, f"🏆 {nombre.upper()} GANA · {motivo}", "arb")


def _declarar_ganador(estado, ev):
    """Lo que acaba el combate sin esperar a las rondas: una retirada, una descalificación."""
    decision = next((d for d in _reglas(estado)["decisiones"]
                     if d["id"] == ev.get("decision") and not d.get("por_rondas")), None)
    if decision and ev.get("color") in LADOS:
        _decidir(estado, ev, ev["color"], decision)


def _quitar_decision(estado, es_ronda):
    historial = estado["historial"]
    del historial[max(
        i for i, h in enumerate(historial)
        if h.get("esDecision") and bool(h.get("esRonda")) == es_ronda
    )]


def _reabrir(estado, _ev):
    """Deshace lo último que se cerró: el combate o, si la siguiente no ha empezado, la ronda."""
    cerrada = estado["rondas"][-1] if estado["rondas"] else None
    if estado["ganadorManualColor"]:
        _quitar_decision(estado, es_ronda=False)
        estado.update(SIN_GANADOR)
        if not cerrada or cerrada["id"] != estado["ronda"]:
            _agregar_log(estado, "↩ El Juez Central retira la decisión", "arb")
            return
    elif not cerrada or estado["empezada"]:
        return
    # También cuando se ganó por rondas: lo que se cerró fue la última.
    _quitar_decision(estado, es_ronda=True)
    estado["rondas"].pop()
    estado.update(
        ronda=cerrada["id"], fase="cierre", cierre={"motivo": cerrada["motivo"]}, activo=False,
        empezada=True, segundos=cerrada["segundos"],
        seguirConDiferencia=cerrada["seguirConDiferencia"],
    )
    _agregar_log(estado, f"↩ {_ronda(estado)['es']}: la reabre el Juez Central", "arb")


# ══════════════════════════════════════════
#  RELOJ Y RESET
# ══════════════════════════════════════════

def _crono_start(estado, ev):
    if estado["fase"] == "cierre":
        return
    accion_comun(estado, ev)
    if estado["fase"] == "ronda" and estado["activo"] and not estado["empezada"]:
        estado.update(empezada=True, toques=[])


def _crono_reset(estado, ev):
    if estado["fase"] == "ronda":
        accion_comun(estado, ev)


def _reset(estado, _ev):
    """A cero, con la misma duración y los mismos jueces."""
    nuevo = estado_inicial(estado["reglamento"])
    nuevo.update({k: estado[k] for k in ("segundosMax", "numJueces", "nombresJueces")})
    nuevo["segundos"] = nuevo["segundosMax"]
    estado.update(nuevo)
    _agregar_log(estado, "↺ Reset", "arb")


ACCIONES = {
    "punto_juez": _punto_juez,
    "punto_corregido": _punto_corregido,
    "gamjeum": _gamjeum,
    "anular_entrada": _anular_entrada,
    "acabar_ronda": _acabar_ronda,
    "seguir_ronda": _seguir_ronda,
    "cerrar_ronda": _cerrar_ronda,
    "saltar_descanso": _saltar_descanso,
    "declarar_ganador": _declarar_ganador,
    "reabrir": _reabrir,
    "crono_start": _crono_start,
    "crono_reset": _crono_reset,
    "reset": _reset,
}


def aplicar_evento(estado, ev, broadcast_ganador_cb=None, broadcast_alerta_cb=None,
                   broadcast_derrota_cb=None):
    """
    Aplica un evento al estado. Recibe lo mismo que la del motor de hapkido, aunque
    aquí no hay alerta que avisar: con la diferencia, la ronda se para.
    """
    accion = ev.get("accion")
    decidido = estado["ganadorManualColor"]
    if decidido and accion in ACCIONES_BLOQUEADAS_TRAS_GANADOR:
        return estado

    ACCIONES.get(accion, accion_comun)(estado, ev)
    _al_dia(estado)

    if estado["ganadorManualColor"] and not decidido:
        derrota = estado["derrotaData"]
        if derrota and broadcast_derrota_cb:
            broadcast_derrota_cb(derrota["perdedor"], derrota["razon"])
        if broadcast_ganador_cb:
            broadcast_ganador_cb(
                estado["ganadorPendienteNombre"], estado["ganadorManualColor"],
                estado["ganadorManualMotivo"],
            )
    return estado


# ══════════════════════════════════════════
#  GUARDAR
# ══════════════════════════════════════════

def falta_para_guardar(estado):
    """Lo que falta para poder guardarlo, o None. Ir por delante no es ganar."""
    empezado = estado["historial"] or estado["empezada"]
    if estado["ganadorManualColor"] or not empezado:
        return None
    return (
        "El combate todavía no tiene ganador. Cierra las rondas que faltan o declara una "
        "decisión. Para descartarlo, usa RESET."
    )


def guardar_combate_snapshot(estado):
    """El combate tal como se guarda. El marcador son las rondas ganadas."""
    rondas = copy.deepcopy(estado["rondas"])
    sin_cerrar = all(r["id"] != estado["ronda"] for r in rondas)
    if sin_cerrar and (estado["empezada"] or _de_la_ronda(estado)):
        rondas.append({
            "id": estado["ronda"], "ganador": None, "por": None, "motivo": None,
            "cuentas": copy.deepcopy(estado["cuentas"]), "segundos": estado["segundos"],
        })

    def puntos(juez, lado):
        return sum(h["pts"] for h in estado["historial"] if (h["juez"], h["color"]) == (juez, lado))

    def faltas(lado):
        return sum(h.get("infractor") == lado for h in estado["historial"])

    ganador, motivo = estado["ganadorManualColor"] or None, estado["ganadorManualMotivo"] or None
    return {
        "nombre_hong": estado["nombreHong"],
        "nombre_chung": estado["nombreChung"],
        "marcador_hong": estado["ganadas"]["hong"],
        "marcador_chung": estado["ganadas"]["chung"],
        "esq_hong": puntos("esquinas", "hong"),
        "esq_chung": puntos("esquinas", "chung"),
        # Lo que entró por el Juez Central: las faltas del rival y las correcciones.
        "arb_hong": puntos("arbitro", "hong"),
        "arb_chung": puntos("arbitro", "chung"),
        "kyong_hong": 0,
        "kyong_chung": 0,
        "faltas_hong": faltas("hong"),
        "faltas_chung": faltas("chung"),
        "num_jueces": estado["numJueces"],
        "duracion_segundos": estado["segundosMax"],
        "ronda_final": rondas[-1]["id"] if rondas else estado["ronda"],
        "historial_completo": copy.deepcopy(estado["historial"]),
        "jueces_detalle": {
            "sistema": "rondas",
            "rondas": rondas,
            "nombres": copy.deepcopy(estado["nombresJueces"]),
            "log": copy.deepcopy(estado["log"]),
            "resultado": {
                "ganador_manual": ganador, "motivo": motivo, "por": estado["ganadorPor"] or None,
            },
        },
        "ganador_manual": ganador,
        "motivo_ganador": motivo,
    }
