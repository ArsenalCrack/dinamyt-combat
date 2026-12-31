"""
Un campeonato de hapkido de antes, vuelto a jugar con el motor de hoy.

`actas/hapkido.json` se grabó con el motor de la versión 8af4e64, la última con
el reglamento de hapkido escrito en el código. Lleva combates y grupos de
figuras ficticios: lo que se tocó en el tatami y cómo quedó todo, letra por
letra, con el registro y los avisos. Aquí se repite y tiene que quedar igual.
Desde entonces solo ha cambiado el redondeo de los cuartos de punto, que ahora
es el de la pantalla: un 2,25 se guarda 2,3 y no 2,2.

Cada combate se juega dos veces, la segunda con los lados cambiados. Y además
hay partidas al azar, con toques sin sentido incluidos, de las que solo se
guarda la huella.

Si falla, un campeonato de hapkido ya no da lo mismo que antes. Si el cambio es
a propósito, se vuelve a grabar desde `backend/` y se revisa la diferencia:

    python tests/test_acta_hapkido.py --grabar
"""

import copy
import hashlib
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

from app.engine.combate_engine import (  # noqa: E402
    aplicar_evento, estado_inicial, guardar_combate_snapshot,
)
from app.engine.figuras_engine import (  # noqa: E402
    aplicar_evento_figuras, estado_inicial_figuras, guardar_figuras_snapshot,
)
from app.engine.secciones_engine import (  # noqa: E402
    config_categorias_default, generar_secciones,
)

ACTA = Path(__file__).parent / "actas" / "hapkido.json"
PARTIDAS, TOQUES = 40, 150

# ── Lo que se toca en cada combate ────────────────────────────────
#
# Una línea por toque: acción y datos. `YO` y `RIVAL` son los dos lados; se
# juega con YO de rojo y después con YO de azul.

YO, RIVAL = "YO", "RIVAL"


def _punto(juez, lado, pts, nombre):
    return ("punto_juez", {"juez": juez, "color": lado, "pts": pts, "nombre": nombre})


def _jc(lado, nombre="Knock Down"):
    return ("especial", {"color": lado, "pts": 2, "nombre": nombre})


def _kyonggo(lado):
    return ("kyonggo", {"color": lado})


def _gamjeum(lado):
    return ("gamjeum", {"color": lado})


_empezar = ("crono_start", {})
_pausa = ("crono_pause", {})

COMBATES = {
    "Por puntos, a dos rondas": [
        _empezar,
        _punto("j1", YO, 1, "CUERPO"), _punto("j2", YO, 1, "CUERPO"),
        _punto("j3", RIVAL, 2, "GIRO / PAT. CABEZA"), _punto("j4", YO, 3, "GIRO CABEZA"),
        ("crono_seg", {"segundos": 71, "activo": True}),
        _jc(YO, "Derribo/Barrida"), _kyonggo(RIVAL), _pausa,
        ("ronda", {"ronda": "r2"}), ("crono_reset", {"segundosMax": 120}), _empezar,
        _punto("j1", RIVAL, 3, "GIRO CABEZA"), _punto("j2", RIVAL, 3, "GIRO CABEZA"),
        _gamjeum(YO), _jc(RIVAL, "Proyeccion"), _pausa,
    ],
    "Con tres jueces y noventa segundos, y un juez que se corrige": [
        ("set_num_jueces", {"numJueces": 3}), ("crono_reset", {"segundosMax": 90}), _empezar,
        _punto("j1", YO, 2, "GIRO / PAT. CABEZA"), _punto("j1", RIVAL, 1, "CUERPO"),
        ("deshacer_juez", {"juez": "j1", "color": YO}), _punto("j1", YO, 3, "GIRO CABEZA"),
        _punto("j4", RIVAL, 3, "GIRO CABEZA"),
        ("deshacer_juez", {"juez": "j2", "color": YO}), _punto("j3", YO, 1, "CUERPO"),
    ],
    "Seis KyongGo": [_empezar, _punto("j1", YO, 3, "GIRO CABEZA")]
    + [_kyonggo(YO)] * 6
    + [_punto("j2", YO, 1, "CUERPO"), ("cerrar_ganador", {})],
    "Tres GamJeum, con uno deshecho": [
        _gamjeum(YO), _gamjeum(YO), ("deshacer_arbitro", {"color": YO}), _kyonggo(YO),
        ("deshacer_arbitro", {"color": YO}), _gamjeum(YO), _gamjeum(YO),
        ("deshacer_arbitro", {"color": YO}), ("cerrar_ganador", {}),
    ],
    "Doce de diferencia: se reanuda y se da después": [_empezar]
    + [_jc(YO)] * 6
    + [
        _punto("j1", RIVAL, 1, "CUERPO"), _empezar,
        ("cerrar_alerta12", {"reanudar": True}), _punto("j1", RIVAL, 1, "CUERPO"),
        ("declarar_ganador", {"color": YO, "motivo": "Superioridad técnica"}),
        ("cerrar_ganador", {}),
    ],
    "Doce de diferencia: se cierra y hay remontada": [_jc(YO)] * 6
    + [("cerrar_alerta12", {}), _gamjeum(YO), _gamjeum(YO)]
    + [_jc(RIVAL, "Proyeccion")] * 7,
    "Punto de Oro de un juez, aprobado": [
        _punto("j1", YO, 1, "CUERPO"), _punto("j1", RIVAL, 1, "CUERPO"),
        ("ronda", {"ronda": "oro"}), _empezar,
        _punto("j3", YO, 2, "GIRO / PAT. CABEZA"), _punto("j2", RIVAL, 3, "GIRO CABEZA"),
        ("aprobar_oro", {}), ("cerrar_ganador", {}),
    ],
    "Punto de Oro del Juez Central rechazado, y otro aprobado": [
        ("ronda", {"ronda": "oro"}), _jc(YO), ("rechazar_oro", {}), _kyonggo(RIVAL),
        _jc(RIVAL, "Derribo/Barrida"), ("aprobar_oro", {}),
    ],
    "No se presenta": [("descalificar", {"color": YO, "razon": "No presentación"})],
    "La mesa anula uno de cada": [
        _punto("j2", YO, 3, "GIRO CABEZA"), _jc(YO), _kyonggo(YO), _gamjeum(YO),
        _punto("j1", RIVAL, 1, "CUERPO"),
        ("anular_entrada", {"idx": 3}), ("anular_entrada", {"idx": 2}),
        ("anular_entrada", {"idx": 1}), ("anular_entrada", {"idx": 0}),
        ("anular_entrada", {"idx": 7}),
    ],
    "De cuatro jueces a dos a mitad de combate": [
        _punto("j1", YO, 2, "GIRO / PAT. CABEZA"), _punto("j3", YO, 3, "GIRO CABEZA"),
        _punto("j4", RIVAL, 3, "GIRO CABEZA"), ("set_num_jueces", {"numJueces": 2}),
        _punto("j3", RIVAL, 1, "CUERPO"), _punto("j2", RIVAL, 1, "CUERPO"),
    ],
    "Se reinicia a mitad y se vuelve a empezar": [
        ("crono_reset", {"segundosMax": 60}), _punto("j1", YO, 3, "GIRO CABEZA"),
        _gamjeum(RIVAL), ("ronda", {"ronda": "r2"}), ("reset", {}),
        ("nombres", {"nombreHong": "Sara", "nombreChung": "Tomás"}),
        _punto("j1", RIVAL, 1, "CUERPO"),
        ("declarar_ganador", {"color": YO, "motivo": "Decisión del Juez Central"}),
    ],
}


def _competidores(*nombres, especial=()):
    return [
        ("agregar_competidor", {"nombre": n, "club": f"Club {n[0]}", "especial": n in especial})
        for n in nombres
    ]


def _calificar(comp_id, *notas):
    """Turno completo de un competidor: cada juez pone su nota y la confirma."""
    toques = [("activar_competidor", {"competidor_id": comp_id})]
    for i, nota in enumerate(notas, start=1):
        datos = {"juez_id": f"j{i}", "competidor_id": comp_id}
        toques += [("puntuar", {**datos, "valor": nota}), ("confirmar_puntuacion", datos)]
    return toques


FIGURAS = {
    "Cuatro jueces y tres competidores": [
        ("cambiar_nombre_categoria", {"nombre": "Figura a manos libres 15-17"}),
        ("cambiar_descripcion", {"descripcion": "  Intermedios 15-17 años  "}),
        *_competidores("Ana", "Luis", "Sara"),
        *_calificar(1, "8.50", "7.25", "9,10", "8.00"),
        *_calificar(2, "8.60", "7.90", "8.00", "9.99"),
        *_calificar(3, "0.00", "10.00", "7.5", "6.00"),
        ("puntuar", {"juez_id": "j2", "competidor_id": 3, "valor": "7.00"}),
        ("activar_competidor", {"competidor_id": 1}), ("finalizar", {}),
        ("confirmar_puntuacion", {"juez_id": "j2", "competidor_id": 3}),
        ("puntuar", {"juez_id": "j3", "competidor_id": 3, "valor": "7.50"}),
        ("confirmar_puntuacion", {"juez_id": "j3", "competidor_id": 3}),
        ("finalizar", {}),
    ],
    "Empate en el primero y desempate": [
        ("set_num_jueces", {"num_jueces": 2}), *_competidores("Ana", "Luis", "Sara"),
        *_calificar(1, "9.00", "7.00"), *_calificar(2, "8.00", "8.00"),
        *_calificar(3, "7.00", "7.00"), ("reevaluar_empate", {}),
        ("activar_competidor", {"competidor_id": 3}),
        *_calificar(2, "8.10", "8.00"), *_calificar(1, "8.00", "8.00"),
    ],
    "Una categoría especial y un retirado": [
        ("set_num_jueces", {"num_jueces": 3}),
        *_competidores("Ana", "Luis", "Sara", "Tomás", especial=("Sara",)),
        *_calificar(1, "8.00", "8.00", "8.00"), *_calificar(3, "5.00", "5.00", "5.00"),
        *_calificar(2, "8.00", "9.00"), ("cerrar_puntuacion", {}),
        ("puntuar", {"juez_id": "j3", "competidor_id": 2, "valor": "7.00"}),
        ("activar_competidor", {"competidor_id": 2}),
        ("puntuar", {"juez_id": "j3", "competidor_id": 2, "valor": "7.00"}),
        ("confirmar_puntuacion", {"juez_id": "j3", "competidor_id": 2}),
        ("eliminar_competidor", {"competidor_id": 4}), ("finalizar", {}),
    ],
    "Llega alguien cuando ya había podio": [
        ("set_num_jueces", {"num_jueces": 2}), *_competidores("Ana"),
        *_calificar(1, "9.00", "9.00"), *_competidores("Luis"),
        *_calificar(2, "9.50", "9.50"), ("reset_figuras", {}),
    ],
}


# ── Volver a jugar ────────────────────────────────────────────────

def _lado(valor, yo):
    rival = "chung" if yo == "hong" else "hong"
    return {YO: yo, RIVAL: rival}.get(valor, valor)


def _sin_horas(e):
    """El estado entero menos las horas, que son otras en cada corrida.

    Y menos lo que lo grabado no llevaba: con qué reglamento se juega y el
    aviso de descalificado.
    """
    e = copy.deepcopy(e)
    assert e.pop("reglamento") == "hapkido-gha"
    e.pop("derrotaData", None)
    for x in e["log"]:
        x.pop("ts")
    for h in e.get("historial", []):
        h.pop("momento")
    if e.get("oroPuntoPendiente"):
        e["oroPuntoPendiente"].pop("momento")
    for d in e.get("desempates", []):
        d.pop("ts")
    return e


def _tocar(e, avisos, accion, datos):
    if accion == "anular_entrada" and "firma" not in datos and datos["idx"] < len(e["historial"]):
        h = e["historial"][datos["idx"]]
        datos = {**datos, "firma": {k: h[k] for k in ("juez", "color", "pts", "momento")}}
    aplicar_evento(
        e, {"accion": accion, **datos},
        broadcast_ganador_cb=lambda *a: avisos.append(["ganador", *a]),
        broadcast_alerta_cb=lambda a: avisos.append(["alerta", dict(a)]),
        broadcast_derrota_cb=lambda *a: avisos.append(["derrota", *a]),
    )


def combate_jugado(toques, yo):
    """El estado al acabar esos toques, y los avisos que salieron."""
    e, avisos = estado_inicial(), []
    _tocar(e, avisos, "nombres", {"nombreHong": "Ana", "nombreChung": "Luis"})
    for accion, datos in toques:
        _tocar(e, avisos, accion, {k: _lado(v, yo) for k, v in datos.items()})
    return e, avisos


def figuras_jugadas(toques):
    e = estado_inicial_figuras()
    for accion, datos in toques:
        aplicar_evento_figuras(e, {"accion": accion, **datos})
    return e


def jugar_combate(toques, yo):
    e, avisos = combate_jugado(toques, yo)
    acta = guardar_combate_snapshot(e)
    # El historial y el registro ya están en el estado.
    acta.pop("historial_completo")
    acta["jueces_detalle"].pop("log")
    return {"estado": _sin_horas(e), "acta": acta, "avisos": avisos}


def jugar_figuras(toques):
    e = figuras_jugadas(toques)
    acta = guardar_figuras_snapshot(e)
    return {"estado": _sin_horas(e), "ranking": acta["ranking"],
            "completas": acta["puntuaciones_completas"]}


# ── Partidas al azar ──────────────────────────────────────────────
#
# Solo se usa `random()`: es lo único que Python promete que no cambia de una
# versión a otra para la misma semilla.

def _elegir(azar, lista):
    return lista[int(azar.random() * len(lista))]


def _combate_al_azar(semilla):
    azar, e, avisos = random.Random(semilla), estado_inicial(), []
    lados = ("hong", "chung")
    for _ in range(TOQUES):
        lado = _elegir(azar, lados)
        juez = _elegir(azar, ("j1", "j2", "j3", "j4", "j5", "jx", "nadie"))
        opciones = (
            ("punto_juez", {"juez": juez, "color": lado, "pts": _elegir(azar, (1, 2, 3)), "nombre": "p"}),
            ("punto_juez", {"juez": "j1", "color": _elegir(azar, ("hong", "chung", "verde")),
                            "pts": _elegir(azar, (0, -1, 0.5, 11, "2", "x", None)), "nombre": "raro"}),
            ("especial", {"color": _elegir(azar, ("hong", "chung", "verde")), "pts": 2, "nombre": "e"}),
            ("especial", {"color": lado, "pts": 2, "nombre": "e"}),
            ("kyonggo", {"color": lado}), ("gamjeum", {"color": lado}),
            ("deshacer_juez", {"juez": juez, "color": lado}),
            ("deshacer_juez", {"juez": juez}),
            ("deshacer_arbitro", {"color": lado}),
            ("anular_entrada", {"idx": int(azar.random() * (len(e["historial"]) + 1))}),
            ("set_num_jueces", {"numJueces": _elegir(azar, (1, 2, 3, 4, 7, "x"))}),
            ("nombres", {"nombreHong": _elegir(azar, ("Ana", "", None)), "nombreChung": "Luis"}),
            ("set_nombre_juez", {"juez": juez, "nombre": "Marta"}),
            ("crono_start", {}), ("crono_pause", {}),
            ("crono_reset", {"segundosMax": _elegir(azar, (30, 60, 5, None, "x"))}),
            ("crono_seg", {"segundos": _elegir(azar, (0, 10, 5000, "x")), "activo": azar.random() < 0.5}),
            ("ronda", {"ronda": _elegir(azar, ("r1", "r2", "oro"))}),
            ("aprobar_oro", {}), ("rechazar_oro", {}),
            ("cerrar_alerta12", {"reanudar": azar.random() < 0.5}),
            ("cerrar_ganador", {}), ("no_existe", {}),
        )
        accion, datos = _elegir(azar, opciones)
        # Lo que cierra el combate, de tarde en tarde: si no, casi toda la
        # partida ocurre con el marcador bloqueado.
        if azar.random() < 0.04:
            accion, datos = _elegir(azar, (
                ("declarar_ganador", {"color": lado, "motivo": _elegir(azar, ("Decisión", "", None))}),
                ("descalificar", {"color": lado, "razon": "Conducta antideportiva"}),
                ("descalificar", {"color": "verde"}),
            ))
        elif e["ganadorManualColor"] and azar.random() < 0.3:
            accion, datos = "reset", {}
        _tocar(e, avisos, accion, datos)
    return {"estado": _sin_horas(e), "avisos": avisos}


def _figuras_al_azar(semilla):
    azar, e = random.Random(semilla), estado_inicial_figuras()
    for _ in range(TOQUES):
        comp = int(azar.random() * 5) + 1
        activo = e["competidor_activo_id"] or comp
        juez = _elegir(azar, ("j1", "j2", "j3", "j4", "j5"))
        nota = f"{int(azar.random() * 10)}.{_elegir(azar, ('00', '25', '50'))}"
        opciones = (
            ("agregar_competidor", {"nombre": _elegir(azar, ("Ana", "Luis", "Sara", " ")),
                                    "club": "Club", "especial": azar.random() < 0.2}),
            ("eliminar_competidor", {"competidor_id": comp}),
            ("activar_competidor", {"competidor_id": comp}),
            ("cerrar_puntuacion", {}), ("finalizar", {}), ("reevaluar_empate", {}),
            ("set_num_jueces", {"num_jueces": _elegir(azar, (2, 2, 3, 4, 9, "x"))}),
            ("set_nombre_juez", {"juez_id": juez, "nombre": "Marta"}),
            ("cambiar_nombre_categoria", {"nombre": _elegir(azar, ("Defensa 3", "", "manos  libres"))}),
            ("cambiar_descripcion", {"descripcion": "15-17 años"}),
            ("puntuar", {"juez_id": juez, "competidor_id": comp, "valor": _elegir(azar, (nota, "8.5", "x"))}),
            ("reset", {}),
        )
        if azar.random() < 0.7:
            datos = {"juez_id": juez, "competidor_id": activo}
            aplicar_evento_figuras(e, {"accion": "puntuar", **datos, "valor": nota})
            aplicar_evento_figuras(e, {"accion": "confirmar_puntuacion", **datos})
        else:
            accion, datos = _elegir(azar, opciones[:-1] if azar.random() < 0.9 else opciones)
            aplicar_evento_figuras(e, {"accion": accion, **datos})
    return {"estado": _sin_horas(e), "ranking": guardar_figuras_snapshot(e)["ranking"]}


def _huella(cosa):
    texto = json.dumps(cosa, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


# ── Lo grabado ────────────────────────────────────────────────────
#
# De cada estado se guarda solo lo que cambia respecto a uno recién empezado,
# que también está grabado.

def _de_partida():
    return {"combate": _sin_horas(estado_inicial()), "figuras": _sin_horas(estado_inicial_figuras())}


def _lo_que_cambia(jugado, partida):
    estado = jugado["estado"]
    return {**jugado, "estado": {k: v for k, v in estado.items() if k not in partida or v != partida[k]}}


def _categorias():
    config = config_categorias_default()
    return {"config": config, "secciones": [s["clave"] for s in generar_secciones(config["modalidades"])]}


def _titulo(titulo, yo):
    return f"{titulo} · {'rojo' if yo == 'hong' else 'azul'}"


def escribir_acta(ruta, contenido):
    """JSON con cada entrada del registro o del historial en su línea: se revisa mejor."""
    texto = json.dumps(contenido, ensure_ascii=False, indent=1)
    # Lo que va entre comillas se salta: dentro también puede haber corchetes.
    texto = re.sub(
        r'[{\[](?:"(?:[^"\\]|\\.)*"|[^{}\[\]"])*[}\]]',
        lambda m: re.sub(r"\s*\n\s*", " ", m.group()), texto,
    )
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text(texto + "\n", encoding="utf-8", newline="\n")


def _grabar():
    partida = _de_partida()
    todo = {
        "de_partida": partida,
        "combates": {
            _titulo(titulo, yo): _lo_que_cambia(jugar_combate(toques, yo), partida["combate"])
            for titulo, toques in COMBATES.items() for yo in ("hong", "chung")
        },
        "figuras": {
            titulo: _lo_que_cambia(jugar_figuras(toques), partida["figuras"])
            for titulo, toques in FIGURAS.items()
        },
        "categorias": _categorias(),
        "azar": {
            "combates": [_huella(_combate_al_azar(s)) for s in range(PARTIDAS)],
            "figuras": [_huella(_figuras_al_azar(s)) for s in range(PARTIDAS)],
        },
    }
    escribir_acta(ACTA, todo)


GRABADO = json.loads(ACTA.read_text(encoding="utf-8")) if ACTA.exists() else {}


def _entero(jugado, tipo):
    return {**jugado, "estado": {**GRABADO["de_partida"][tipo], **jugado["estado"]}}


def _por_json(cosa):
    # Lo grabado pasó por JSON: así una tupla y una lista son lo mismo.
    return json.loads(json.dumps(cosa, ensure_ascii=False))


@pytest.mark.parametrize("yo", ["hong", "chung"])
@pytest.mark.parametrize("titulo", list(COMBATES))
def test_cada_combate_queda_igual(titulo, yo):
    grabado = _entero(GRABADO["combates"][_titulo(titulo, yo)], "combate")
    assert _por_json(jugar_combate(COMBATES[titulo], yo)) == grabado


@pytest.mark.parametrize("titulo", list(FIGURAS))
def test_cada_grupo_de_figuras_queda_igual(titulo):
    grabado = _entero(GRABADO["figuras"][titulo], "figuras")
    assert _por_json(jugar_figuras(FIGURAS[titulo])) == grabado


def test_se_empieza_igual():
    assert _por_json(_de_partida()) == GRABADO["de_partida"]
    assert _por_json(_categorias()) == GRABADO["categorias"]


@pytest.mark.parametrize("semilla", range(PARTIDAS))
def test_las_partidas_al_azar_quedan_igual(semilla):
    assert _huella(_combate_al_azar(semilla)) == GRABADO["azar"]["combates"][semilla]
    assert _huella(_figuras_al_azar(semilla)) == GRABADO["azar"]["figuras"][semilla]


if __name__ == "__main__":
    if sys.argv[1:] != ["--grabar"]:
        sys.exit(__doc__)
    _grabar()
    print("grabado", ACTA)
