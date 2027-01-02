"""
Las actas de un campeonato de taekwondo: la lista de reportes, el Excel, el PDF y lo
que ve el público. El marcador son las rondas ganadas, y de cada ronda se ven los
puntos y, si con ellos no basta, quién se la llevó y por qué.

Los combates se juegan en el tatami y se guardan como en un evento. Cómo se lee lo que
se imprime está en `test_impresos_hapkido.py`.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest  # noqa: E402
from test_impresos_hapkido import _excel, _pdf  # noqa: E402
from test_tatami_en_vivo import app  # noqa: E402, F401
from test_tatami_taekwondo import TRES, punto, ronda, t  # noqa: E402, F401

from app.api.reportes import _build_query  # noqa: E402

RONDAS = [
    "Ronda 1: 2-0 · Ronda 2: 3-3 (gana Chung por decisión de los jueces) · "
    "Ronda 3: 9-5 (gana Chung: Hong llegó a 5 Gam-jeom)",
    "Ronda 1: 4-4 (gana Hong por los puntos con giro) · Ronda 2: 0-1 (sin terminar) · Retirada (WDR)",
]


def _guarda(t):  # noqa: F811
    t.toca("jc", "cerrar_ganador")
    assert t.toca("jc", "nuevo_combate") is None


@pytest.fixture()
def jugados(t):  # noqa: F811
    """Dos combates guardados: uno que llega a la tercera ronda y otro que acaba en retirada."""
    t.combate(jueces=3)
    ronda(t, "hong")
    t.toca("jc", "crono_start")
    punto(t, "hong", 3, TRES)
    punto(t, "chung", 3)
    t.toca("jc", "acabar_ronda")
    t.toca("jc", "cerrar_ronda", color="chung")  # empatados: lo señalan los jueces
    t.toca("jc", "saltar_descanso")
    t.toca("jc", "crono_start")
    punto(t, "hong", 6)
    t.toca("jc", "punto_corregido", color="hong", pts=3)
    for _ in range(5):
        t.toca("jc", "gamjeum", color="hong")
    t.toca("jc", "cerrar_ronda")
    _guarda(t)

    t.toca("jc", "nombres", nombreHong="Sara & Co", nombreChung="=1+1")
    t.toca("jc", "crono_start")
    punto(t, "hong", 4)
    punto(t, "chung", 3)
    punto(t, "chung", 1)
    t.toca("jc", "acabar_ronda")
    t.toca("jc", "cerrar_ronda")
    t.toca("jc", "saltar_descanso")
    t.toca("jc", "crono_start")
    punto(t, "chung", 1)
    t.toca("jc", "declarar_ganador", color="chung", decision="WDR")
    _guarda(t)
    return t


@pytest.fixture()
def filas(jugados):
    return sorted(_build_query({}).all(), key=lambda fila: fila[0].id)


def _pide(t, ruta):  # noqa: F811
    r = t.app.test_client().get(
        ruta, headers={"Authorization": f"Bearer {t.tokens['arbitro']}"})
    assert r.status_code == 200, r.get_json()
    return r.get_json()


def test_la_lista_de_reportes(jugados):
    lista = _pide(jugados, f"/api/reportes/combates?campeonato_id={jugados.camp_id}")["combates"]
    assert sorted((c["id"], c["marcador_hong"], c["marcador_chung"], c["ganador"], c["rondas_resumen"])
                  for c in lista) == [(1, 1, 2, "chung", RONDAS[0]), (2, 1, 0, "chung", RONDAS[1])]


def test_el_excel(filas):
    resultados, detalle, figuras = _excel(filas, "es").values()
    encabezado, uno, dos = resultados[2:]
    assert encabezado[7:12] == ["Rondas 1", "Rondas 2", "Ganador", "Ronda Final", "Rondas (Hong-Chung)"]
    assert uno[5:12] == ["Ana", "Luis [E5EEFF]", 1, "2 [E5EEFF]", "Luis", "Ronda 3", RONDAS[0]]
    # Un nombre que parece una fórmula se queda como texto.
    assert dos[5:12] == ["Sara & Co", "=1+1 [E5EEFF]", 1, "0 [E5EEFF]", "=1+1", "Ronda 2", RONDAS[1]]
    assert len(figuras) == 1, "aquí no hay figuras"

    # Quién dio cada punto, con su correo, que en el tatami no se ve.
    puntos = [[str(x).split(" [")[0] for x in f] for f in detalle[1:]]
    de_cada = {f[11]: f[4:11] + f[14:] for f in puntos if f[0] == "1"}
    assert de_cada["PATADA A LA CABEZA"] == [
        "arbitro", "Rosa", "jc@prueba.test", "Juez Central", "directo", "hong", "3",
        "Ronda 3", "Corrección JC"]
    assert de_cada["GIRO A LA CABEZA"] == [
        "j1, j2", "Marta, Iván", "uno@prueba.test, dos@prueba.test", "Juez 1, Juez 2",
        "asignacion", "hong", "6", "Ronda 3", "Punto Normal"]
    assert de_cada["Gam-jeom #5 · Hong"][5:] == ["chung", "1", "Ronda 3", "Gam-jeom"]
    assert de_cada["Ronda 2: 3–3 (por decisión de los jueces)"][5:] == [
        "chung", "0", "Ronda 2", "Decisión JC"]


def test_el_pdf(filas):
    _titulo, encabezado, tabla, _rondas, rondas, _jueces, _quienes, _detalle, detalle = _pdf(filas, "es")
    assert "WT Competition Rules" in encabezado
    assert [f[4:10] for f in tabla] == [
        ["Rojo/Comp.", "Azul/Cat.", "Rondas 1", "Rondas 2", "Ganador", "Ronda"],
        ["Ana", "Luis", "1", "2", "Luis", "Ronda 3"],
        # Cada celda es un párrafo de reportlab, que se escribe como HTML.
        ["Sara &amp; Co", "=1+1", "1", "0", "=1+1", "Ronda 2"],
    ]
    assert [f[3] for f in rondas] == ["Rondas jugadas", *RONDAS]
    assert ["1", "j1, j2", "Marta, Iván", "uno@prueba.test, dos@prueba.test"] in [f[:4] for f in detalle]


def test_en_ingles(filas):
    resultados = next(iter(_excel(filas, "en").values()))
    assert [f[11] for f in resultados[3:]] == [
        "Round 1: 2-0 · Round 2: 3-3 (Chung wins by judges' decision) · "
        "Round 3: 9-5 (Chung wins: Hong reached 5 Gam-jeom)",
        "Round 1: 4-4 (Hong wins on turning-kick points) · Round 2: 0-1 (not finished) · Withdrawal (WDR)",
    ]


def test_lo_que_ve_el_publico(jugados):
    r = jugados.app.test_client().get(f"/api/resultados/campeonato/{jugados.camp_id}")
    uno, dos = sorted(r.get_json()["resultados"], key=lambda x: x["id"])
    assert (uno["hong"], uno["chung"], uno["ganador"]["nombre"]) == (
        {"nombre": "Ana", "marcador": 1}, {"nombre": "Luis", "marcador": 2}, "Luis")
    assert uno["rondas"] == [
        {"hong": 2, "chung": 0}, {"hong": 3, "chung": 3}, {"hong": 9, "chung": 5}]
    assert dos["rondas"] == [{"hong": 4, "chung": 4}, {"hong": 0, "chung": 1}]
