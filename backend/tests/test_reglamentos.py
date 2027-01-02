"""
Los reglamentos de `app/reglamentos`: que cada uno esté bien hecho, y que el
programa juegue con lo que dice.

Para lo segundo se compite con uno inventado, con otros números y otros nombres
en todo. Si algo de hapkido siguiera escrito en el código, saldría aquí.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest  # noqa: E402
from test_impresos_hapkido import _excel, _pdf  # noqa: E402
from test_tatami_en_vivo import _guardados, app, t  # noqa: E402, F401

from app.engine.combate_engine import estado_inicial  # noqa: E402
from app.engine.secciones_engine import (  # noqa: E402
    config_categorias_default, emparejar_seccion, generar_secciones,
)
from app.artes import ARTES  # noqa: E402
from app.reglamentos import REGLAMENTOS, cargar  # noqa: E402

WEB = Path(__file__).resolve().parents[2] / "frontend" / "src" / "reglamentos"


# ══════════════════════════════════════════════════════════════════
#  Cada paquete, bien hecho
# ══════════════════════════════════════════════════════════════════

def test_la_web_lleva_la_misma_copia():
    copias = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in WEB.glob("*.json")}
    assert copias == REGLAMENTOS


@pytest.mark.parametrize("nombre", sorted(REGLAMENTOS))
def test_el_paquete_cuadra(nombre):
    r = REGLAMENTOS[nombre]
    c, f = r["combate"], r.get("figuras")
    assert r["id"] == nombre and r["fuente"]["autor"] and r["fuente"]["edicion"]
    assert r["arte"] in ARTES
    assert bool(f) == any(m["tipo_llave"] == "figuras" for m in r["modalidades"])

    # Todo grupo de cinturón existe y, de partida, cae en una sola categoría.
    grupos = {x["grupo"] for x in r["cinturones"]}
    assert {g for x in r["rangos_cinturon"] for g in x["grupos"]} == grupos
    de_partida = [g for x in r["rangos_cinturon"] if x.get("de_partida") for g in x["grupos"]]
    assert sorted(de_partida) == sorted(grupos)

    for jueces in (c["jueces"], *([f["jueces"]] if f else [])):
        # En el tatami no hay papeles más allá del Juez 4.
        assert 1 <= jueces["minimo"] <= jueces["defecto"] <= jueces["maximo"] <= 4
    if f:
        assert len(f["criterios"]) >= f["jueces"]["maximo"], "algún juez se queda sin criterio"

    assert c["duracion"] in c["duraciones"] and c["voz_ganador"]
    assert len({x["id"] for x in c["rondas"]}) == len(c["rondas"])
    assert sum(bool(x.get("decisiva")) for x in c["rondas"]) <= 1
    # Más de diez puntos de un toque no los admite el motor.
    puntos = c["puntos_esquina"] + c.get("puntos_central", [])
    assert all(0 < p["pts"] <= 10 for p in puntos)

    textos = r["cinturones"] + puntos + c["rondas"] + c.get("decisiones", [])
    textos += [x[k] for x in c["rondas"] for k in ("pantalla", "boton", "reporte")]
    assert all(x["es"] and x["en"] for x in textos)


@pytest.mark.parametrize("nombre", sorted(
    n for n, r in REGLAMENTOS.items() if r["combate"].get("sistema") == "rondas"))
def test_el_paquete_por_rondas_cuadra(nombre):
    c = REGLAMENTOS[nombre]["combate"]
    assert len(c["rondas"]) == 2 * c["gana_con"] - 1, "alguien llega siempre a las que pide"
    assert 1 <= c["coinciden"]["jueces"] <= c["jueces"]["minimo"]
    assert c["coinciden"]["margen_ms"] > 0 and c["descanso"] > 0 and c["superioridad"] > 0
    valores = [p["pts"] for p in c["puntos_esquina"]]
    assert len(valores) == len(set(valores)), "el valor dice qué técnica fue"
    falta = c["faltas"]["gamjeum"]
    assert 0 < falta["al_rival"] <= falta["al_rival_final"] and falta["maximo"] > 0
    assert 0 < falta["final_segundos"] < min(c["duraciones"])
    decisiones = c["decisiones"]
    assert len({d["id"] for d in decisiones}) == len(decisiones)
    assert [bool(d.get("por_rondas")) for d in decisiones].count(True) == 1


@pytest.mark.parametrize("nombre", sorted(n for n, r in REGLAMENTOS.items() if r.get("pesos")))
def test_con_los_pesos_oficiales_nadie_se_queda_sin_sitio(nombre):
    r = REGLAMENTOS[nombre]
    for modalidad in config_categorias_default(nombre)["modalidades"]:
        secciones = generar_secciones([modalidad], r["pesos"])
        assert len({s["clave"] for s in secciones}) == len(secciones)
        for s in secciones:
            s["competidores"] = []
        for genero in ("MASCULINO", "FEMENINO"):
            for edad in range(12, 60):
                for peso in [x / 2 for x in range(40, 280)]:
                    s = emparejar_seccion(secciones, {
                        "modalidad": modalidad["nombre"], "genero": genero, "edad": edad,
                        "peso": peso, "grupo_cinturon": r["cinturones"][-1]["grupo"]})
                    assert s and s["peso"], (genero, edad, peso)
                    s["competidores"].append(peso)
        # Y cada corte tiene su hueco: ninguno tapa al siguiente.
        negros = [s for s in secciones if s["cinturon"] == secciones[-1]["cinturon"]]
        assert all(s["competidores"] for s in negros)


# ══════════════════════════════════════════════════════════════════
#  Un campeonato con otro reglamento
# ══════════════════════════════════════════════════════════════════

def _ronda(ident, es, en, **mas):
    return {"id": ident, "es": es, "en": en, **mas,
            "pantalla": {"es": es.upper(), "en": en.upper()},
            "boton": {"es": es, "en": en}, "reporte": {"es": es, "en": en}}


INVENTADO = {
    "id": "inventado",
    "arte": "inventada",
    "nombre": "Reglamento inventado",
    "organismo": "Liga Inventada",
    "fuente": {"autor": "Nadie", "edicion": "Ninguna"},
    "modalidades": [
        {"nombre": "PELEA", "tipo_llave": "combate", "genero": "mixto"},
        {"nombre": "FORMA", "tipo_llave": "figuras", "genero": "separado"},
    ],
    "edades": ["10-17", "20+"],
    "cinturones": [
        {"es": "Morado", "en": "Purple", "grupo": "NUEVOS"},
        {"es": "Plateado", "en": "Silver", "grupo": "VIEJOS"},
    ],
    "rangos_cinturon": [
        {"nombre": "Nuevos", "grupos": ["NUEVOS"], "de_partida": True},
        {"nombre": "Viejos", "grupos": ["VIEJOS"], "de_partida": True},
        {"nombre": "Todos", "grupos": ["NUEVOS", "VIEJOS"]},
    ],
    "combate": {
        "jueces": {"minimo": 1, "maximo": 3, "defecto": 2},
        "duraciones": [40, 45],
        "duracion": 45,
        "voz_ganador": "BRAVO",
        "rondas": [
            _ronda("uno", "Primera", "First"),
            _ronda("subita", "Muerte Súbita", "Sudden Death", decisiva=True),
            _ronda("dos", "Segunda", "Second"),
        ],
        "puntos_esquina": [{"pts": 4, "es": "TOQUE", "en": "TOUCH"}],
        "puntos_central": [{"pts": 5, "es": "Caída", "en": "Fall"}],
        "faltas": {
            "kyonggo": {"nombre": "Aviso", "resta": 0.25, "maximo": 3},
            "gamjeum": {"nombre": "Castigo", "resta": 2, "maximo": 2},
        },
        "superioridad": 7,
    },
    "figuras": {
        "jueces": {"minimo": 1, "maximo": 2, "defecto": 2},
        "nota_maxima": 5,
        "criterios": [{"id": "ritmo", "nombre": "Ritmo"}, {"id": "forma", "nombre": "Línea"}],
        "categorias": ["FORMA"],
    },
}


def _textos(cosa):
    """Todos los textos de un paquete, estén donde estén."""
    if isinstance(cosa, dict):
        return {x for v in cosa.values() for x in _textos(v)}
    if isinstance(cosa, list):
        return {x for v in cosa for x in _textos(v)}
    return {cosa} if isinstance(cosa, str) else set()


def _sin_rastro_de_hapkido(cosa):
    """Ningún nombre del reglamento de hapkido aparece en `cosa`."""
    # Menos los cinturones: «Rojo» y «Azul» son también los lados del combate. Y
    # lo que va todo en minúscula («oro», «figuras») son claves, no nombres.
    suyos = _textos({k: v for k, v in REGLAMENTOS["hapkido-gha"].items() if k != "cinturones"})
    texto = json.dumps(cosa, ensure_ascii=False)
    assert [s for s in suyos if s != s.lower() and s in texto] == []


@pytest.fixture()
def inventado(monkeypatch):
    """Los campeonatos que se creen sin decir cuál usan el reglamento inventado."""
    from sqlalchemy import event

    from app.models.campeonato import Campeonato

    monkeypatch.setitem(REGLAMENTOS, "inventado", INVENTADO)

    # No vale cambiar el valor de partida de la columna: SQLAlchemy lo guarda la
    # primera vez que inserta, y otra prueba pudo hacerlo antes.
    def al_crearlo(_campeonato, _args, datos):
        datos.setdefault("reglamento", "inventado")

    event.listen(Campeonato, "init", al_crearlo)
    yield
    event.remove(Campeonato, "init", al_crearlo)


def _apuntes(t):
    return [(h["nombre"], h["pts"]) for h in t.e["historial"]]


def test_un_reglamento_que_no_esta_no_se_cambia_por_otro():
    with pytest.raises(KeyError):
        cargar("no-existe")
    with pytest.raises(KeyError):
        estado_inicial("no-existe")


def test_el_tatami_empieza_con_el_del_campeonato(inventado, t):
    assert t.e == {
        **estado_inicial(), "reglamento": "inventado", "ronda": "uno",
        "segundos": 45, "segundosMax": 45, "numJueces": 2,
        "jueces": {j: {"hong": 0, "chung": 0} for j in ("j1", "j2", "j3")},
        "nombresJueces": {"j1": "", "j2": "", "j3": ""},
    }
    assert t.publico_ve()["reglamento"] == "inventado"
    t.combate()
    for pide, quedan in ((9, 3), (0, 1), ("x", 1), (2, 2)):
        t.toca("jc", "set_num_jueces", numJueces=pide)
        assert t.e["numJueces"] == quedan


def test_las_faltas_restan_y_descalifican_segun_el(inventado, t):
    t.combate()
    t.toca("jc", "kyonggo", color="hong")
    t.toca("jc", "gamjeum", color="hong")
    assert _apuntes(t) == [("Aviso #1 (−0.25)", -0.25), ("Castigo #1", -2)]
    assert [x["txt"].split(" · ")[0] for x in t.e["log"][:2]] == ["🔴 Castigo −2", "🔴 Aviso #1 −0.25 — Hong"]
    # Se deshacen por lo que restaron, y la cuenta baja.
    t.toca("jc", "deshacer_arbitro", color="hong")
    assert (t.e["arbHong"], t.e["faltasHong"], t.e["kyongHong"]) == (-0.25, 0, 1)
    h = t.e["historial"][0]
    t.toca("jc", "anular_entrada", idx=0, firma={k: h[k] for k in ("juez", "color", "pts", "momento")})
    assert (t.e["arbHong"], t.e["kyongHong"]) == (0, 0)

    for _ in range(2):
        t.toca("jc", "gamjeum", color="hong")
    assert t.e["ganadorManualMotivo"] == "Descalificación del oponente — 2 Castigo"
    t.toca("jc", "cerrar_ganador")
    t.toca("jc", "reset")
    assert t.e["reglamento"] == "inventado" and t.e["numJueces"] == 2
    t.combate()
    for _ in range(3):
        assert not t.e["ganadorManualColor"]
        t.toca("jc", "kyonggo", color="chung")
    assert t.e["ganadorManualMotivo"] == "Descalificación del oponente — 3 advertencias (Aviso)"


def test_la_diferencia_que_avisa_es_la_suya(inventado, t):
    t.combate()
    t.toca("jc", "especial", color="hong", pts=5, nombre="Caída")
    t.punto("j1", "hong", 3, "TOQUE")
    assert t.e["alerta12Data"] is None  # 6,5
    t.punto("j2", "hong", 1, "TOQUE")
    assert t.e["alerta12Data"]["diferencia"] == "7.0"


def test_en_su_ronda_decisiva_el_primer_punto_espera(inventado, t):
    t.combate()
    t.toca("jc", "ronda", ronda="subita")
    t.punto("j1", "chung", 4, "TOQUE")
    assert t.e["oroPendienteAprobacion"] and t.e["historial"] == []
    t.toca("jc", "rechazar_oro")
    t.punto("j2", "hong", 4, "TOQUE")
    t.toca("jc", "aprobar_oro")
    assert t.e["ganadorManualMotivo"] == "Muerte Súbita"
    assert t.visto("publico", "ganador-flash")[-1]["motivo"] == "Muerte Súbita"
    _sin_rastro_de_hapkido(t.a_la_vista())


def test_en_una_llave_sin_ganador_dice_como_desempatar(inventado, t):
    t.toca("jc", "activar_tatami")
    llave = t.llave("Ana", "Luis")
    assert t.toca("jc", "activar_combate_llave", llave_id=llave.id) is None
    assert (t.e["reglamento"], t.e["segundosMax"]) == ("inventado", 45)
    t.punto("j1", "hong", 1)
    t.punto("j1", "chung", 1)
    assert t.toca("jc", "nuevo_combate") == (
        "En un combate de eliminación debe haber un ganador. "
        "Usa Muerte Súbita o la decisión del Juez Central para desempatar."
    )


def test_las_figuras_llevan_sus_criterios_y_su_nota_maxima(inventado, t):
    t.toca("jc", "activar_tatami")
    grupo = t.llave("Sara", "Tomás", tipo="figuras", nombre="FORMA")
    assert t.toca("jc", "activar_grupo_figuras", llave_id=grupo.id) is None
    assert (t.e["reglamento"], t.e["num_jueces"]) == ("inventado", 2)
    assert t.e["criterios"] == [
        {"id": "ritmo", "nombre": "Ritmo", "max_pts": 5}, {"id": "forma", "nombre": "Línea", "max_pts": 5},
    ]
    assert t.e["nombres_jueces"] == {"j1": "", "j2": ""}
    quien = t.e["competidores"][0]["id"]
    t.toca("jc", "activar_competidor", competidor_id=quien)
    for nota, vale in (("5.01", None), ("5.00", 5.0), ("4.75", 4.75)):
        t.toca("j1", "puntuar", juez_id="j1", competidor_id=quien, valor=nota)
        assert t.e["puntuaciones"][str(quien)].get("j1") == vale
    for pide, quedan in ((9, 2), (0, 1)):
        t.toca("jc", "set_num_jueces", num_jueces=pide)
        assert t.e["num_jueces"] == quedan
    _sin_rastro_de_hapkido(t.a_la_vista())
    t.toca("jc", "reset_figuras")
    assert (t.e["reglamento"], t.e["num_jueces"]) == ("inventado", 1)


def test_de_un_combate_al_siguiente_y_de_vuelta_sigue_siendo_el_mismo(inventado, t):
    t.combate(segundos=40, jueces=3)
    t.punto("j1", "hong", 4, "TOQUE")
    t.toca("jc", "nuevo_combate")
    assert (t.e["reglamento"], t.e["segundos"], t.e["segundosMax"], t.e["numJueces"]) == ("inventado", 40, 40, 3)
    t.toca("jc", "cambiar_categoria", categoria="figuras")
    assert t.e["criterios"][0]["nombre"] == "Ritmo"
    t.toca("jc", "agregar_competidor", nombre="Sara")
    t.toca("jc", "nuevo_combate")
    assert t.e["criterios"][0]["nombre"] == "Ritmo"
    t.toca("jc", "cambiar_categoria", categoria="combate")
    assert (t.e["reglamento"], t.e["segundos"]) == ("inventado", 45)


@pytest.mark.parametrize("idioma, primera, subita", [
    ("es", "Primera", "Muerte Súbita"), ("en", "First", "Sudden Death"),
])
def test_se_imprime_con_sus_nombres(inventado, t, idioma, primera, subita):
    t.combate()
    t.punto("j1", "hong", 4, "TOQUE")
    t.toca("jc", "kyonggo", color="chung")
    t.toca("jc", "gamjeum", color="chung")
    t.toca("jc", "ronda", ronda="subita")
    t.punto("j2", "hong", 4, "TOQUE")
    t.toca("jc", "aprobar_oro")
    t.toca("jc", "cerrar_ganador")
    assert t.toca("jc", "nuevo_combate") is None

    from app.extensions import db
    from app.models.campeonato import Campeonato
    from app.models.tatami import Tatami

    filas = [(c, db.session.get(Tatami, t.id), db.session.get(Campeonato, t.camp_id)) for c in _guardados()]
    excel, pdf = _excel(filas, idioma), _pdf(filas, idioma)
    resultados, detalle = list(excel.values())[:2]
    assert resultados[3][10:12] == [subita, f"{primera}: 2--2.25 · {subita}: 2-0"]
    azul = "[E5EEFF]"  # las faltas fueron del azul
    assert [f[14:16] for f in detalle[2:4]] == [
        [f"{primera} {azul}", f"Aviso {azul}"], [f"{primera} {azul}", f"Castigo {azul}"],
    ]
    assert "Liga Inventada" in pdf[1]
    _sin_rastro_de_hapkido([excel, pdf])


def test_las_categorias_de_partida_son_las_suyas(inventado, t):
    cinturones = [{"activa": True, "valor": "Nuevos", "grupos": ["NUEVOS"]},
                  {"activa": True, "valor": "Viejos", "grupos": ["VIEJOS"]}]
    edades = [{"activa": True, "tipo": "individual", "valor": v} for v in ("10-17", "20+")]
    esperado = {"modalidades": [
        {"nombre": n, "tipo_llave": tipo, "activa": True,
         "categorias": {"genero": genero, "cinturon": cinturones, "edad": edades, "peso": []}}
        for n, tipo, genero in (("PELEA", "combate", "mixto"), ("FORMA", "figuras", "separado"))
    ]}
    assert config_categorias_default("inventado") == esperado
    respuesta = t.app.test_client().get(
        f"/api/campeonatos/{t.camp_id}/config-categorias",
        headers={"Authorization": f"Bearer {t.tokens['arbitro']}"},
    )
    assert respuesta.get_json() == {"config": esperado, "guardada": False}
