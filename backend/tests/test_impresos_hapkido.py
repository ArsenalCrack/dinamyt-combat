"""
Las actas impresas de un campeonato de hapkido: el Excel y el PDF.

Se imprimen los combates y las figuras ficticios de `test_acta_hapkido.py`, y
cada celda tiene que decir lo mismo que en `actas/impresos_hapkido.json`,
grabado con la versión 8af4e64 y con el redondeo de hoy (se cuenta allí). Del
PDF se mira lo que se le manda escribir, no el dibujo: así vale también donde no
está instalado reportlab.

Si el cambio es a propósito, se vuelve a grabar desde `backend/` y se revisa la
diferencia:

    python tests/test_impresos_hapkido.py --grabar
"""

import json
import os
import re
import sys
import types
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest  # noqa: E402
from test_acta_hapkido import (  # noqa: E402
    COMBATES, FIGURAS, combate_jugado, escribir_acta, figuras_jugadas,
)

from app import create_app  # noqa: E402
from app.api.reportes import _generar_excel, _generar_pdf  # noqa: E402
from app.config import DevelopmentConfig  # noqa: E402
from app.engine.combate_engine import guardar_combate_snapshot  # noqa: E402
from app.engine.figuras_engine import guardar_figuras_snapshot  # noqa: E402
from app.extensions import db  # noqa: E402
from app.filei18n import trad  # noqa: E402

DevelopmentConfig.SQLALCHEMY_DATABASE_URI = "sqlite://"

IMPRESOS = Path(__file__).parent / "actas" / "impresos_hapkido.json"
HORA = datetime(2026, 3, 14, 15, 30)  # UTC: las 10:30 en Colombia

JUECES = {
    "arbitro": {"nombre": "Rosa", "email": "jc@prueba.test", "asignacion": "Juez Central",
                "rol_tatami": "arbitro", "origen": "directo"},
    "j1": {"nombre": "Marta", "email": "uno@prueba.test", "asignacion": "Juez 1",
           "rol_tatami": "j1", "origen": "asignacion"},
    "j2": {"nombre": "Iván", "asignacion": "Juez 2", "rol_tatami": "j2", "origen": "asignacion"},
}


@contextmanager
def _evento():
    """Las filas que reciben los reportes, con una llave ya terminada en la base."""
    from app.models.campeonato import Campeonato
    from app.models.combate import Combate
    from app.models.llave import Llave
    from app.models.tatami import Tatami

    with create_app("development").app_context():
        db.create_all()
        camp = Campeonato(nombre="Copa de prueba", activo=True)
        db.session.add(camp)
        db.session.flush()
        final = Llave(
            campeonato_id=camp.id, tipo="combate", nombre="Avanzados 15-17", estado="terminada",
            estructura={
                "rondas": [[{"comp1": {"nombre": "Ana", "club": "Club A"},
                             "comp2": {"nombre": "Luis", "club": "Club L"}, "ganador": 1}]],
                "campeon": {"nombre": "Ana", "club": "Club A"},
            },
        )
        db.session.add(final)
        db.session.commit()

        tatami, filas = Tatami(numero=2), []
        for toques in COMBATES.values():
            s = guardar_combate_snapshot(combate_jugado(toques, "hong")[0])
            for h in s["historial_completo"]:
                h["momento"] = None  # la hora de cada toque es otra en cada corrida
            detalle = {**s.pop("jueces_detalle"), "asignaciones": JUECES}
            if not filas:
                detalle["llave"] = {"llave_id": final.id, "nombre": final.nombre, "ronda_nombre": "Final"}
                detalle["nombre_categoria"] = "Avanzados 15-17 · Final"
            manual, _ = s.pop("ganador_manual"), s.pop("motivo_ganador")
            hong, chung = s["marcador_hong"], s["marcador_chung"]
            filas.append(Combate(
                id=len(filas) + 1, created_at=HORA, jueces_detalle=detalle,
                ganador=manual or ("hong" if hong > chung else "chung" if chung > hong else "empate"),
                **s,
            ))
        for toques in FIGURAS.values():
            s = guardar_figuras_snapshot(figuras_jugadas(toques))
            primero = next((r for r in s["ranking"] if not r["especial"]), None)
            filas.append(Combate(
                id=len(filas) + 1, created_at=HORA, ronda_final="figuras", duracion_segundos=0,
                num_jueces=s["num_jueces"], historial_completo=s["log"],
                nombre_hong=primero["nombre"] if primero else s["nombre_categoria"],
                nombre_chung=s["nombre_categoria"],
                marcador_hong=primero["total"] if primero else 0.0, marcador_chung=0.0,
                ganador="hong" if primero else "empate",
                jueces_detalle={**s, "asignaciones": JUECES},
            ))
        yield [(c, tatami, camp) for c in filas]
        db.session.remove()
        db.drop_all()


def _sin_fecha_de_hoy(texto):
    return re.sub(r"\d\d/\d\d/\d{4} \d\d:\d\d", "HOY", texto)


def _excel(filas, idioma):
    """Cada hoja del Excel, fila a fila. Las celdas de color llevan su color."""
    import openpyxl

    def celda(c):
        color = c.fill.start_color.rgb[2:] if c.fill.fill_type and c.row > 1 else ""
        return f"{c.value} [{color}]" if color in ("FFE5E8", "E5EEFF") else c.value

    libro = openpyxl.load_workbook(_generar_excel(filas, "Copa de prueba", trad(idioma)))
    hojas = {h.title: [[celda(c) for c in fila] for fila in h.iter_rows()] for h in libro}
    primera = next(iter(hojas.values()))
    primera[0] = [_sin_fecha_de_hoy(primera[0][0])]
    primera[1] = primera[1][:1]
    return hojas


def _pdf(filas, idioma):
    """Lo que se escribe en el PDF, en orden: párrafos y tablas."""
    escrito = []

    class Documento:
        def __init__(self, *_, **__):
            pass

        def build(self, historia):
            escrito.extend(x for x in historia if x)

    class Tabla(list):
        def __init__(self, filas, **_):
            super().__init__(filas)

        def setStyle(self, _):  # noqa: N802 — el nombre es de reportlab
            pass

    def nada(*_, **__):
        return None

    partes = {
        "reportlab": {}, "reportlab.lib": {},
        "reportlab.lib.pagesizes": {"A4": (0, 0), "landscape": nada},
        "reportlab.lib.colors": {"HexColor": nada, "white": None},
        "reportlab.lib.enums": {"TA_CENTER": 1, "TA_LEFT": 0},
        "reportlab.lib.styles": {"getSampleStyleSheet": lambda: {"Title": None, "Normal": None},
                                 "ParagraphStyle": nada},
        "reportlab.lib.units": {"cm": 1},
        "reportlab.platypus": {
            "SimpleDocTemplate": Documento, "Table": Tabla, "TableStyle": nada,
            "Paragraph": lambda texto, _: _sin_fecha_de_hoy(texto), "Spacer": nada, "HRFlowable": nada,
        },
    }
    modulos = {}
    for nombre, cosas in partes.items():
        modulos[nombre] = types.ModuleType(nombre)
        vars(modulos[nombre]).update(cosas)
    modulos["reportlab.lib"].colors = modulos["reportlab.lib.colors"]
    with mock.patch.dict(sys.modules, modulos):
        _generar_pdf(filas, "Copa de prueba", trad(idioma))
    return escrito


def _imprimir():
    zona = {k: v for k, v in os.environ.items() if k not in ("TZ", "ZONA_HORARIA")}
    with mock.patch.dict(os.environ, zona, clear=True), _evento() as filas:
        # En inglés basta con una muestra: cambian los títulos, no las cuentas.
        muestra = [filas[0], filas[2], filas[-3]]
        return {
            "es": {"excel": _excel(filas, "es"), "pdf": _pdf(filas, "es")},
            "en": {"excel": _excel(muestra, "en"), "pdf": _pdf(muestra, "en")},
        }


@pytest.fixture(scope="module")
def impreso():
    return json.loads(json.dumps(_imprimir(), ensure_ascii=False))


@pytest.mark.parametrize("formato", ["excel", "pdf"])
@pytest.mark.parametrize("idioma", ["es", "en"])
def test_se_imprime_lo_mismo_que_antes(impreso, idioma, formato):
    grabado = json.loads(IMPRESOS.read_text(encoding="utf-8"))
    assert impreso[idioma][formato] == grabado[idioma][formato]


if __name__ == "__main__":
    if sys.argv[1:] != ["--grabar"]:
        sys.exit(__doc__)
    escribir_acta(IMPRESOS, _imprimir())
    print("grabado", IMPRESOS)
