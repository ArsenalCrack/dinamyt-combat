"""
Un tatami de taekwondo en vivo: tres jueces, el Juez Central y el público.

Qué vale y qué no en un combate está en `test_reglamento_taekwondo.py`. Aquí, lo que
pone el canal: el reloj del servidor, los avisos, la llave y lo que se guarda.
"""

import copy
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest  # noqa: E402
from test_tatami_en_vivo import _guardados, app, montar_tatami  # noqa: E402, F401

from app.engine.combate_rondas_engine import ACCIONES, estado_inicial  # noqa: E402
from app.extensions import db  # noqa: E402
from app.sockets import combate_ns  # noqa: E402

TRES = ("j1", "j2", "j3")


@pytest.fixture()
def t(app, tmp_path, monkeypatch):  # noqa: F811
    with montar_tatami(app, tmp_path, monkeypatch, TRES, reglamento="taekwondo-wt") as tatami:
        yield tatami


def punto(t, lado, pts, jueces=("j1", "j2")):
    """Lo ven esos jueces, cada uno desde su celular."""
    for juez in jueces:
        assert t.toca(juez, "punto_juez", juez=juez, color=lado, pts=pts) is None


def ronda(t, lado):
    """Una ronda que gana ese lado, hasta dejar lista la siguiente."""
    t.toca("jc", "crono_start")
    punto(t, lado, 2)
    t.toca("jc", "acabar_ronda")
    t.toca("jc", "cerrar_ronda")
    t.toca("jc", "saltar_descanso")


def test_un_combate_de_principio_a_fin(t):
    assert t.e == estado_inicial("taekwondo-wt")
    t.combate(segundos=60, jueces=3)
    t.toca("jc", "set_nombre_juez", juez="j1", nombre="Marta")
    t.toca("jc", "crono_start")
    t.segundos(10)
    punto(t, "hong", 3, ("j1", "j3"))
    t.toca("jc", "gamjeum", color="chung")
    t.segundos(50)
    # A cero, la ronda queda por cerrar, y el público lo ve sin que nadie toque nada.
    ve = t.publico_ve()
    assert (ve["fase"], ve["segundos"], ve["activo"], t.ts["crono_activo"]) == ("cierre", 0, False, False)
    assert ve["cierre"] == {"motivo": "tiempo", "ganador": "hong", "por": "puntos"}
    assert t.toca("jc", "cerrar_ronda") is None

    # El descanso corre solo y, al acabar, deja lista la siguiente con su duración.
    assert (t.e["fase"], t.e["segundos"], t.ts["crono_activo"]) == ("descanso", 60, True)
    t.segundos(59)
    assert t.visto("publico", "crono")[-1] == {"segundos": 1, "activo": True}
    t.segundos(1)
    ve = t.publico_ve()
    assert (ve["fase"], ve["ronda"], ve["segundos"], ve["activo"]) == ("ronda", "r2", 60, False)
    assert t.ts["crono_activo"] is False

    t.toca("jc", "crono_start")
    t.segundos(5)
    for _ in range(3):
        punto(t, "chung", 6, TRES)
    # Con la diferencia se para el reloj del servidor, no solo el de la pantalla.
    assert (t.e["cierre"]["motivo"], t.ts["crono_activo"]) == ("diferencia", False)
    t.toca("jc", "cerrar_ronda")
    t.toca("jc", "saltar_descanso")
    assert t.ts["crono_activo"] is False and t.visto("publico", "ganador-flash") == []

    ronda(t, "chung")
    assert t.visto("publico", "ganador-flash") == [
        {"tipo": "ganador-flash", "nombre": "Luis", "color": "chung", "motivo": "Por rondas (PTF)"}]
    # Hasta que el Juez Central cierra el aviso no se hace nada más.
    t.toca("jc", "nuevo_combate")
    assert _guardados() == []
    t.toca("jc", "cerrar_ganador")
    assert t.toca("jc", "nuevo_combate") is None

    (c,) = _guardados()
    guardado = c.to_dict(include_historial=True)
    assert {k: guardado[k] for k in (
        "nombre_hong", "nombre_chung", "marcador_hong", "marcador_chung", "esq_hong", "esq_chung",
        "arb_hong", "arb_chung", "kyong_hong", "kyong_chung", "faltas_hong", "faltas_chung",
        "num_jueces", "duracion_segundos", "ronda_final", "ganador",
    )} == {
        "nombre_hong": "Ana", "nombre_chung": "Luis", "marcador_hong": 1, "marcador_chung": 2,
        "esq_hong": 3, "esq_chung": 20, "arb_hong": 1, "arb_chung": 0, "kyong_hong": 0, "kyong_chung": 0,
        "faltas_hong": 0, "faltas_chung": 1, "num_jueces": 3, "duracion_segundos": 60,
        "ronda_final": "r3", "ganador": "chung",
    }
    assert [(h["juez_nombre"], h["juez_asignacion"], h["nombre"], h["tiempo"])
            for h in guardado["historial_completo"][:3]] == [
        ("Marta, Sol", "Juez 1, Juez 3", "PATADA A LA CABEZA", 50),
        ("Rosa", "Juez Central", "Gam-jeom #1 · Chung", 50),
        ("Rosa", "Juez Central", "Ronda 1: 4–0", 0),
    ]
    detalle = guardado["jueces_detalle"]
    assert [r["ganador"] for r in detalle["rondas"]] == ["hong", "chung", "chung"]
    assert {r: a["nombre"] for r, a in detalle["asignaciones"].items()} == {
        "arbitro": "Rosa", "j1": "Marta", "j2": "Iván", "j3": "Sol"}

    # El tatami queda a cero con la misma configuración, y ya va por el segundo.
    limpio = estado_inicial("taekwondo-wt")
    limpio.update(segundos=60, segundosMax=60, log=t.e["log"])
    limpio["nombresJueces"]["j1"] = "Marta"
    assert t.e == limpio and t.publico_ve()["_num_combate"] == 2


def test_sin_ganador_no_se_guarda(t):
    t.combate(jueces=3)
    ronda(t, "hong")
    motivo = t.toca("jc", "nuevo_combate")
    assert motivo.startswith("El combate todavía no tiene ganador.")
    assert _guardados() == [] and t.e["ganadas"] == {"hong": 1, "chung": 0}
    # Uno sin empezar se cambia por otro, como siempre.
    t.toca("jc", "reset")
    assert t.toca("jc", "nuevo_combate") is None and _guardados() == []


def test_en_una_llave_avanza_quien_gana(t):
    t.toca("jc", "activar_tatami")
    llave = t.llave("Ana", "Luis", "Sara", "Tomás")
    rojo = llave.estructura["rondas"][0][0]["comp1"]["nombre"]
    assert t.toca("jc", "activar_combate_llave", llave_id=llave.id) is None
    assert t.e["reglamento"] == "taekwondo-wt" and t.publico_ve()["_mostrar_arbol"] is True
    assert "no tiene ganador" not in (t.toca("jc", "nuevo_combate") or "")
    ronda(t, "hong")
    assert t.publico_ve()["_mostrar_arbol"] is False
    assert "no tiene ganador" in t.toca("jc", "nuevo_combate")
    db.session.refresh(llave)
    assert llave.estructura["rondas"][0][0].get("ganador") is None
    ronda(t, "hong")
    t.toca("jc", "cerrar_ganador")
    assert t.toca("jc", "nuevo_combate") is None
    db.session.refresh(llave)
    assert llave.estructura["rondas"][1][0]["comp1"]["nombre"] == rojo

    # En la otra semifinal no se presenta el rojo: pasa el azul, sin un solo punto.
    azul = llave.estructura["rondas"][0][1]["comp2"]["nombre"]
    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    t.toca("jc", "declarar_ganador", color="chung", decision="WDR")
    t.toca("jc", "cerrar_ganador")
    assert t.toca("jc", "nuevo_combate") is None
    db.session.refresh(llave)
    assert llave.estructura["rondas"][1][0]["comp2"]["nombre"] == azul
    c = _guardados()[1]
    assert (c.ganador, c.marcador_hong, c.marcador_chung) == ("chung", 0, 0)
    assert c.jueces_detalle["resultado"]["motivo"] == "Retirada (WDR)"


def test_un_combate_decidido_se_puede_reabrir_antes_de_guardarlo(t):
    t.combate(jueces=3)
    ronda(t, "hong")
    ronda(t, "hong")
    t.toca("jc", "cerrar_ganador")
    motivo = t.toca("jc", "gamjeum", color="hong")
    assert motivo.startswith("El combate ya tiene ganador.")
    assert t.toca("jc", "cerrar_ronda", color="hong").startswith("El combate ya tiene ganador.")
    assert t.toca("jc", "reabrir") is None
    assert (t.e["ronda"], t.e["fase"], t.e["ganadorManualColor"]) == ("r2", "cierre", "")
    t.toca("jc", "cerrar_ronda")
    assert t.e["ganadorManualColor"] == "hong" and len(t.visto("publico", "ganador-flash")) == 2


def test_el_reloj_se_para_con_lo_que_para_la_ronda(t):
    t.combate(jueces=3)
    for accion, datos in (("gamjeum", {"color": "hong"}), ("acabar_ronda", {}),
                          ("declarar_ganador", {"color": "hong", "decision": "DSQ"})):
        t.toca("jc", "reset")
        t.toca("jc", "nombres", nombreHong="Ana", nombreChung="Luis")
        t.toca("jc", "crono_start")
        assert t.ts["crono_activo"] is True
        for _ in range(5):
            t.toca("jc", accion, **datos)
        assert (t.ts["crono_activo"], t.publico_ve()["activo"]) == (False, False), accion
    assert t.visto("publico", "derrota") == [{"perdedor": "Luis", "razon": "Descalificación (DSQ)"}]


def test_seguir_la_ronda_pone_el_reloj_en_marcha(t):
    t.combate(segundos=60, jueces=3)
    t.toca("jc", "crono_start")
    t.segundos(5)
    t.toca("jc", "acabar_ronda")
    t.toca("jc", "seguir_ronda")
    t.segundos(5)
    assert (t.e["segundos"], t.ts["crono_activo"]) == (50, True)


def test_apagar_el_tatami_en_el_descanso_y_volver(t):
    t.combate(jueces=3)
    t.toca("jc", "crono_start")
    punto(t, "hong", 2)
    t.toca("jc", "acabar_ronda")
    t.toca("jc", "cerrar_ronda")
    t.segundos(20)
    t.toca("jc", "desactivar_tatami")
    assert (t.e["segundos"], t.e["activo"], t.ts["crono_activo"]) == (40, False, False)
    t.toca("jc", "activar_tatami")
    t.toca("jc", "crono_start")
    t.segundos(40)
    assert (t.e["fase"], t.e["ronda"], t.e["empezada"]) == ("ronda", "r2", False)


def test_tras_reiniciar_el_servidor_sigue_donde_estaba(t):
    t.combate(jueces=3)
    t.toca("jc", "crono_start")
    punto(t, "hong", 2)
    t.toca("jc", "acabar_ronda")
    t.toca("jc", "cerrar_ronda")
    antes = copy.deepcopy(t.e)
    combate_ns.tatami_states.clear()
    combate_ns._snapshots_cargados = False
    t.manda("publico", "pedir")
    assert t.e == {**antes, "activo": False} and t.e["fase"] == "descanso"
    assert t.ts["crono_activo"] is False
    t.toca("jc", "saltar_descanso")
    t.toca("jc", "crono_start")
    punto(t, "chung", 3)
    assert t.e["cuentas"]["chung"]["puntos"] == 3


def test_el_mismo_toque_reenviado_cuenta_una_vez(t):
    """Sin confirmación, el celular lo manda otra vez con el mismo número."""
    t.combate(jueces=3)
    t.toca("jc", "crono_start")
    for _ in range(3):
        t.toca("j1", "punto_juez", ev_id="uno", juez="j1", color="hong", pts=2)
    assert [len(x["jueces"]) for x in t.e["toques"]] == [1]
    t.toca("j2", "punto_juez", juez="j2", color="hong", pts=2)
    assert t.e["cuentas"]["hong"]["puntos"] == 2


def test_dos_toques_a_la_vez_coinciden_aunque_uno_llegue_tarde(t, monkeypatch):
    from app.engine import combate_rondas_engine as motor

    t.combate(jueces=3)
    t.toca("jc", "crono_start")
    hora = t.gente["j1"].emit("hora", namespace="/combate", callback=True)
    assert abs(hora - time.time() * 1000) < 5000, "el celular pregunta la hora al servidor"
    t.toca("j1", "punto_juez", juez="j1", color="hong", pts=2)
    # El de Juez 2 tarda cuatro segundos en llegar, y dice cuándo lo pulsó.
    monkeypatch.setattr(motor, "_ahora_ms", lambda: int(time.time() * 1000) + 4000)
    t.toca("j2", "punto_juez", juez="j2", color="hong", pts=2, pulsado=t.e["toques"][0]["ts"] + 300)
    assert t.e["cuentas"]["hong"]["puntos"] == 2


def test_un_juez_solo_marca_puntos(t):
    t.combate(jueces=3)
    t.toca("jc", "crono_start")
    antes = copy.deepcopy(t.e)
    datos = {"color": "hong", "pts": 2, "decision": "DSQ", "idx": 0, "numJueces": 2}
    for accion in set(ACCIONES) - {"punto_juez"}:
        assert t.toca("j1", accion, **datos) == "Esta acción requiere Juez Central.", accion
    assert t.toca("j1", "punto_juez", juez="j2", color="hong", pts=2) == "Solo puedes puntuar como Juez 1."
    assert t.e == antes


def test_sin_los_nombres_no_se_cierra_nada(t):
    t.toca("jc", "activar_tatami")
    for accion in ("crono_start", "punto_corregido", "cerrar_ronda", "declarar_ganador", "gamjeum"):
        assert t.toca("jc", accion, color="hong", pts=2, decision="WDR") == (
            "Ingresa los nombres de ambos competidores antes de continuar."), accion


def test_lo_apuntado_sin_conexion_no_se_suma(t):
    t.combate(jueces=3)
    t.toca("jc", "crono_start")
    t.toca("j1", "proponer_registro_local",
           entradas=[{"ts": 1, "etiqueta": "+2 PATADA AL PETO", "color": "hong", "pts": 2}])
    # La mesa lo lee…
    assert t.a_la_vista()["_propuestas_local"]["j1"]["entradas"][0]["pts"] == 2
    motivo = t.toca("jc", "resolver_registro_local", rol="j1", aplicar=True)
    assert motivo.startswith("Con este reglamento un punto es de varios jueces")
    assert t.e["historial"] == [] and "j1" in t.ts["propuestas_local"]
    # …y lo descarta cuando ya ha corregido lo que hiciera falta.
    assert t.toca("jc", "resolver_registro_local", rol="j1", aplicar=False) is None
    assert t.ts["propuestas_local"] == {}


def test_este_reglamento_no_trae_figuras(t):
    t.toca("jc", "activar_tatami")
    antes = copy.deepcopy(t.e)
    grupo = t.llave("Sara", "Tomás", tipo="figuras", nombre="FORMA")
    no_hay = "El reglamento de este campeonato no tiene figuras."
    assert t.toca("jc", "cambiar_categoria", categoria="figuras") == no_hay
    assert t.toca("jc", "activar_grupo_figuras", llave_id=grupo.id) == no_hay
    assert t.e == antes and t.ts["categoria_activa"] == "combate"
    assert t.toca("jc", "cambiar_categoria", categoria="combate") is None
    # Tampoco se crea a mano.
    r = t.app.test_client().post(
        "/api/llaves", headers={"Authorization": f"Bearer {t.tokens['arbitro']}"},
        json={"campeonato_id": t.camp_id, "tipo": "figuras", "nombre": "FORMA",
              "competidores": [{"nombre": "Sara"}, {"nombre": "Tomás"}]})
    assert (r.status_code, r.get_json()["error"]) == (400, no_hay)


def test_el_publico_no_recibe_correos(t):
    """La pantalla del público se abre sin contraseña."""
    t.combate(jueces=3)
    t.toca("jc", "crono_start")
    punto(t, "hong", 2, TRES)
    t.toca("j1", "punto_juez", juez="j1", color="chung", pts=3)
    t.toca("jc", "gamjeum", color="chung")
    t.toca("jc", "punto_corregido", color="chung", pts=1)
    t.toca("jc", "acabar_ronda")
    t.toca("jc", "cerrar_ronda")
    t.toca("jc", "declarar_ganador", color="hong", decision="DSQ")
    texto = json.dumps(t.publico_ve(), ensure_ascii=False)
    assert "Marta" in texto and "Rosa" in texto and "@" not in texto
