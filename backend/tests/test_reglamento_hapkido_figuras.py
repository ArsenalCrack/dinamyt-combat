"""
El reglamento de figuras de hapkido, tal como lo aplica el motor.

Lo que ya cubría `test_motores.py` (podio, empates, categoría especial) sigue
allí. Aquí va lo que faltaba: con qué criterios se puntúa, cuándo entra una nota
y cuándo no, los topes, y lo que se guarda en el acta.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

from app.engine.figuras_engine import (  # noqa: E402
    aplicar_evento_figuras,
    calcular_ranking,
    calcular_total_competidor,
    criterio_para_juez,
    estado_inicial_figuras,
    guardar_figuras_snapshot,
    nombre_categoria_valido,
    puntuaciones_completas,
)


def hacer(e, accion, **datos):
    return aplicar_evento_figuras(e, {"accion": accion, **datos})


@pytest.fixture()
def e():
    """Dos jueces, tres competidores y Ana en turno."""
    estado = estado_inicial_figuras()
    hacer(estado, "cambiar_nombre_categoria", nombre="Defensa personal")
    hacer(estado, "set_num_jueces", num_jueces=2)
    for nombre in ("Ana", "Luis", "Sara"):
        hacer(estado, "agregar_competidor", nombre=nombre, club="Club Prueba")
    hacer(estado, "activar_competidor", competidor_id=1)
    return estado


def nota(e, comp, juez, valor, confirmar=True, **quien):
    datos = {"juez_id": juez, "competidor_id": comp, **quien}
    hacer(e, "puntuar", valor=valor, **datos)
    if confirmar:
        hacer(e, "confirmar_puntuacion", **datos)


def calificar(e, comp, valor):
    hacer(e, "activar_competidor", competidor_id=comp)
    for juez in ("j1", "j2"):
        nota(e, comp, juez, valor)


# ══════════════════════════════════════════════════════════════════
#  Con qué se puntúa
# ══════════════════════════════════════════════════════════════════

class TestCriterios:
    def test_cada_juez_lleva_el_suyo(self):
        e = estado_inicial_figuras()
        assert e["num_jueces"] == 4 and e["nombre_categoria"] == "Figuras"
        assert [criterio_para_juez(e, f"j{i}")["nombre"] for i in range(1, 5)] == [
            "Técnica", "Fuerza / Potencia", "Equilibrio", "Presentación",
        ]
        assert criterio_para_juez(e, "j5") is None
        assert criterio_para_juez(e, "arbitro") is None

    def test_con_menos_criterios_que_jueces_solo_cuentan_los_que_tienen_uno(self):
        e = estado_inicial_figuras({"criterios": [{"id": "a", "nombre": "Uno"}, {"id": "b", "nombre": "Dos"}]})
        assert criterio_para_juez(e, "j2")["nombre"] == "Dos"
        assert criterio_para_juez(e, "j3") is None
        hacer(e, "agregar_competidor", nombre="Ana")
        calificar(e, 1, "8.00")
        assert e["num_jueces"] == 4 and puntuaciones_completas(e) is True

    def test_sin_criterios_o_sin_competidores_no_hay_nada_completo(self):
        e = estado_inicial_figuras()
        assert puntuaciones_completas(e) is False
        hacer(e, "agregar_competidor", nombre="Ana")
        e["criterios"] = []
        assert puntuaciones_completas(e) is False

    @pytest.mark.parametrize("pedidos, quedan", [(1, 2), (2, 2), (3, 3), (4, 4), (7, 4), (None, 4)])
    def test_entre_dos_y_cuatro_jueces(self, pedidos, quedan):
        e = estado_inicial_figuras()
        hacer(e, "set_num_jueces", num_jueces=pedidos)
        assert e["num_jueces"] == quedan


# ══════════════════════════════════════════════════════════════════
#  Cuándo entra una nota
# ══════════════════════════════════════════════════════════════════

class TestNotas:
    @pytest.mark.parametrize("valor, queda", [
        ("0.00", 0.0), ("9.99", 9.99), ("8,75", 8.75), (" 7.50 ", 7.5),
        ("10.00", None), ("9.999", None), ("8", None), ("-1.00", None), ("", None), (None, None),
    ])
    def test_de_cero_a_nueve_noventa_y_nueve_con_dos_decimales(self, e, valor, queda):
        nota(e, 1, "j1", valor)
        assert e["puntuaciones"]["1"].get("j1") == queda
        # Una nota de 0,00 es una nota: se confirma igual que las demás.
        assert bool(e["puntuaciones_confirmadas"]["1"].get("j1")) is (queda is not None)

    def test_el_total_es_la_suma(self, e):
        nota(e, 1, "j1", "8.15")
        nota(e, 1, "j2", "7.20")
        assert calcular_total_competidor(e, 1) == 15.35
        assert calcular_total_competidor(e, 2) == 0.0
        assert calcular_total_competidor(e, 99) == 0.0

    def test_sin_confirmar_se_puede_corregir(self, e):
        nota(e, 1, "j1", "5.00", confirmar=False)
        nota(e, 1, "j1", "6.00")
        nota(e, 1, "j1", "9.00")  # ya confirmada: no se mueve
        assert e["puntuaciones"]["1"]["j1"] == 6.0

    def test_solo_se_puntua_a_quien_esta_en_turno(self, e):
        nota(e, 2, "j1", "8.00")
        assert e["puntuaciones"]["2"] == {} and e["puntuaciones_confirmadas"]["2"] == {}

    def test_con_la_puntuacion_cerrada_no_entra_nada(self, e):
        nota(e, 1, "j1", "8.00", confirmar=False)
        hacer(e, "cerrar_puntuacion")
        assert e["puntuacion_abierta"] is False
        nota(e, 1, "j1", "3.00")
        nota(e, 1, "j2", "3.00")
        assert e["puntuaciones"]["1"] == {"j1": 8.0} and e["puntuaciones_confirmadas"]["1"] == {}

    def test_no_se_confirma_lo_que_no_se_ha_puntuado(self, e):
        hacer(e, "confirmar_puntuacion", juez_id="j1", competidor_id=1)
        assert e["puntuaciones_confirmadas"]["1"] == {}

    def test_un_estado_antiguo_sin_huecos_tambien_vale(self, e):
        # Estados guardados en disco por una versión anterior.
        e["puntuaciones"].pop("1")
        e["puntuaciones_confirmadas"].pop("1")
        nota(e, 1, "j1", "8.00")
        assert e["puntuaciones"]["1"] == {"j1": 8.0}
        assert e["puntuaciones_confirmadas"]["1"] == {"j1": True}

    def test_el_registro_dice_quien_y_en_que_criterio(self, e):
        nota(e, 1, "j2", "8.50", confirmar=False, juez_nombre="Marta",
             juez_email="marta@prueba.test", juez_asignacion="Juez 2")
        assert e["log"][0]["txt"] == (
            "[j2] Ana: 8.50 (Fuerza / Potencia) · Juez 2: Marta <marta@prueba.test>"
        )
        nota(e, 1, "j1", "8.00")
        assert e["log"][0]["txt"] == "[✓] Ana = 8.00 CONFIRMADO · j1: j1"


# ══════════════════════════════════════════════════════════════════
#  Competidores y turnos
# ══════════════════════════════════════════════════════════════════

class TestCompetidores:
    def test_quitar_a_quien_esta_en_turno_cierra_la_puntuacion(self, e):
        hacer(e, "eliminar_competidor", competidor_id=1)
        assert e["competidor_activo_id"] is None and e["puntuacion_abierta"] is False
        assert [c["nombre"] for c in e["competidores"]] == ["Luis", "Sara"]
        assert "1" not in e["puntuaciones"] and "1" not in e["puntuaciones_confirmadas"]
        # El que llega después no hereda el número de nadie.
        hacer(e, "agregar_competidor", nombre="Tomás")
        assert e["competidores"][-1]["id"] == 4

    def test_quitar_a_otro_no_toca_el_turno(self, e):
        hacer(e, "eliminar_competidor", competidor_id=3)
        assert e["competidor_activo_id"] == 1 and e["puntuacion_abierta"] is True

    def test_activar_a_alguien_que_no_existe_no_hace_nada(self, e):
        hacer(e, "activar_competidor", competidor_id=50)
        assert e["competidor_activo_id"] == 1

    def test_no_se_pasa_al_siguiente_con_notas_sin_confirmar(self, e):
        nota(e, 1, "j1", "8.00")
        nota(e, 1, "j2", "8.00", confirmar=False)
        hacer(e, "activar_competidor", competidor_id=2)
        assert e["competidor_activo_id"] == 1
        assert "puntuaciones pendientes" in e["log"][0]["txt"]

    def test_como_maximo_cincuenta_y_con_nombre(self):
        e = estado_inicial_figuras()
        hacer(e, "agregar_competidor", nombre="   ")
        assert e["competidores"] == []
        for i in range(52):
            hacer(e, "agregar_competidor", nombre=f"C{i}" + "x" * 80, club="c" * 80)
        assert len(e["competidores"]) == 50
        assert len(e["competidores"][0]["nombre"]) == len(e["competidores"][0]["club"]) == 60


# ══════════════════════════════════════════════════════════════════
#  Podio
# ══════════════════════════════════════════════════════════════════

class TestPodio:
    def test_finalizar_a_mano_anuncia_al_primero_y_al_especial(self, e):
        hacer(e, "eliminar_competidor", competidor_id=3)
        hacer(e, "agregar_competidor", nombre="Tomás", especial=True)
        for comp, valor in ((1, "8.00"), (2, "9.00"), (3, "4.00")):
            calificar(e, comp, valor)
        assert e["finalizado"] is True, "se habilita solo con la última nota"
        e["finalizado"], e["puntuacion_abierta"] = False, True
        hacer(e, "finalizar")
        assert e["finalizado"] is True and e["puntuacion_abierta"] is False
        assert [x["txt"] for x in e["log"][:2]] == [
            "[1°] Luis — 18.0 pts", "[1° Especial] Tomás — 8.0 pts",
        ]

    def test_solo_con_especiales_no_hay_primero_normal(self):
        e = estado_inicial_figuras()
        hacer(e, "set_num_jueces", num_jueces=2)
        hacer(e, "agregar_competidor", nombre="Ana", especial=True)
        calificar(e, 1, "7.00")
        hacer(e, "finalizar")
        assert e["log"][0]["txt"] == "[1° Especial] Ana — 14.0 pts"

    def test_no_hay_desempate_antes_de_terminar(self, e):
        calificar(e, 1, "8.00")
        calificar(e, 2, "8.00")
        hacer(e, "reevaluar_empate")
        assert e["desempates"] == [] and e["puntuaciones"]["1"] != {}

    def test_un_empate_entre_tres_se_anuncia_y_se_desempata_entero(self, e):
        for comp in (1, 2, 3):
            calificar(e, comp, "8.00")
        assert e["log"][0]["txt"] == (
            "[PODIO] Empate real en el puesto 1: Ana y Luis y Sara — comparten el puesto"
        )
        hacer(e, "reevaluar_empate")
        assert e["en_desempate"] == [1, 2, 3] and e["competidor_activo_id"] is None
        assert e["puntuacion_abierta"] is False

    def test_quitar_un_juez_tambien_puede_dejarlo_todo_completo(self, e):
        # Con Sara en turno y dos jueces de tres, al quitar el tercero ya no
        # falta nada: se puede desempatar aunque nadie pulsara «finalizar».
        for comp in (1, 2):
            calificar(e, comp, "8.00")
        hacer(e, "activar_competidor", competidor_id=3)
        hacer(e, "set_num_jueces", num_jueces=3)
        nota(e, 3, "j1", "7.00")
        nota(e, 3, "j2", "7.00")
        assert puntuaciones_completas(e) is False
        hacer(e, "set_num_jueces", num_jueces=2)
        assert puntuaciones_completas(e) is True
        assert (e["finalizado"], e["puntuacion_abierta"]) == (False, True)
        hacer(e, "reevaluar_empate")
        assert e["en_desempate"] == [1, 2] and e["puntuacion_abierta"] is False

    def test_si_uno_se_retira_en_el_desempate_los_demas_siguen(self, e):
        for comp in (1, 2, 3):
            calificar(e, comp, "8.00")
        hacer(e, "reevaluar_empate")
        hacer(e, "eliminar_competidor", competidor_id=2)
        assert e["en_desempate"] == [1, 3] and e["finalizado"] is False
        # Ana presenta de nuevo y Sara se retira: no queda con quién desempatar.
        calificar(e, 1, "9.00")
        assert e["puntuacion_abierta"] is True
        hacer(e, "eliminar_competidor", competidor_id=3)
        assert e["finalizado"] is True and e["en_desempate"] == []
        assert e["puntuacion_abierta"] is False
        assert [r["nombre"] for r in calcular_ranking(e)] == ["Ana"]


# ══════════════════════════════════════════════════════════════════
#  Nombre, descripción, reinicio y topes
# ══════════════════════════════════════════════════════════════════

class TestCategoria:
    @pytest.mark.parametrize("nombre, queda", [
        ("defensa  personal", "DEFENSA PERSONAL"), ("Figura 15-17 años", "FIGURA AÑOS"),
        ("Ñandú", "ÑANDÚ"), (None, ""), ("x" * 60, "X" * 40),
    ])
    def test_el_nombre_queda_en_mayusculas_y_solo_con_letras(self, nombre, queda):
        e = estado_inicial_figuras()
        hacer(e, "cambiar_nombre_categoria", nombre=nombre)
        assert e["nombre_categoria"] == queda

    @pytest.mark.parametrize("nombre, vale", [
        ("Figuras", True), ("Defensa personal", True), ("", False), ("  ", False),
        (None, False), ("Figura 1", False),
    ])
    def test_que_nombre_vale(self, nombre, vale):
        assert nombre_categoria_valido(nombre) is vale

    def test_la_descripcion_si_admite_numeros(self, e):
        hacer(e, "cambiar_descripcion", descripcion="  Intermedios 15-17  ")
        assert e["descripcion"] == "Intermedios 15-17"
        hacer(e, "cambiar_descripcion", descripcion="d" * 200)
        assert e["descripcion"] == "d" * 120

    def test_el_nombre_de_los_jueces(self, e):
        hacer(e, "set_nombre_juez", juez_id="j1", nombre="Marta")
        hacer(e, "set_nombre_juez", nombre="nadie")
        assert e["nombres_jueces"] == {"j1": "Marta", "j2": "", "j3": "", "j4": ""}

    @pytest.mark.parametrize("accion", ["reset", "reset_figuras"])
    def test_reiniciar_conserva_la_configuracion(self, e, accion):
        propios = [{"id": "a", "nombre": "Uno"}, {"id": "b", "nombre": "Dos"}]
        e["criterios"] = list(propios)
        e["podio_modo"] = "de una versión anterior"
        calificar(e, 1, "8.00")
        hacer(e, accion)
        limpio = estado_inicial_figuras({"criterios": propios})
        limpio.update(nombre_categoria="DEFENSA PERSONAL", num_jueces=2)
        assert e == limpio

    def test_reiniciar_con_otros_criterios(self, e):
        hacer(e, "reset_figuras", config={"criterios": [{"id": "z", "nombre": "Zeta"}]})
        assert [c["nombre"] for c in e["criterios"]] == ["Zeta"]

    def test_el_registro_tiene_tope(self, e):
        for _ in range(320):
            hacer(e, "cerrar_puntuacion")
            assert len(e["log"]) <= 300
        assert len(e["log"]) == 300

    def test_una_accion_desconocida_no_hace_nada(self, e):
        antes = dict(e)
        assert hacer(e, "no_existe") is e and e == antes


# ══════════════════════════════════════════════════════════════════
#  Lo que se guarda en el acta
# ══════════════════════════════════════════════════════════════════

def test_el_acta_de_figuras(e):
    hacer(e, "cambiar_descripcion", descripcion="15-17 años")
    for comp, valor in ((1, "8.00"), (2, "9.00"), (3, "7.00")):
        calificar(e, comp, valor)
    acta = guardar_figuras_snapshot(e)
    assert acta["tipo"] == "figuras" and acta["num_jueces"] == 2
    assert (acta["nombre_categoria"], acta["descripcion"]) == ("DEFENSA PERSONAL", "15-17 años")
    assert [(r["puesto"], r["nombre"], r["total"], r["club"]) for r in acta["ranking"]] == [
        (1, "Luis", 18.0, "Club Prueba"), (2, "Ana", 16.0, "Club Prueba"),
        (3, "Sara", 14.0, "Club Prueba"),
    ]
    assert acta["ranking"] == calcular_ranking(e)
    assert acta["puntuaciones_completas"] is acta["finalizado"] is True
    assert acta["criterios"] == e["criterios"] and acta["log"] == e["log"]
    # Es una copia: si el tatami sigue, lo guardado no cambia.
    hacer(e, "reset")
    assert len(acta["competidores"]) == 3 and acta["puntuaciones"]["2"] == {"j1": 9.0, "j2": 9.0}
    assert acta["puntuaciones_confirmadas"]["2"] == {"j1": True, "j2": True}
