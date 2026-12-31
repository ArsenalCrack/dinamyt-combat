"""
El reglamento de combate de hapkido, tal como lo aplica el motor.

Es lo que un campeonato de hapkido tiene que seguir dando igual cuando lleguen
los demás reglamentos (PLAN-MULTIARTE, fase 3, en el repo `dinamyt`). Si una de
estas pruebas falla, un combate de hapkido ya no da lo mismo que antes.

Cada regla va por los dos lados, rojo (Hong) y azul (Chung): en el motor son
ramas distintas, y romper una sola no se nota probando la otra.
"""

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

from app.engine.combate_engine import (  # noqa: E402
    aplicar_evento,
    calcular_marcador,
    estado_inicial,
    guardar_combate_snapshot,
)

por_los_dos_lados = pytest.mark.parametrize(
    "lado, rival", [("hong", "chung"), ("chung", "hong")]
)

# Cómo se llama cada cosa en el estado, según el lado.
ARBITRO = {"hong": "arbHong", "chung": "arbChung"}
KYONGGO = {"hong": "kyongHong", "chung": "kyongChung"}
GAMJEUM = {"hong": "faltasHong", "chung": "faltasChung"}
NOMBRE = {"hong": "Ana", "chung": "Luis"}


@pytest.fixture()
def e():
    estado = estado_inicial()
    hacer(estado, "nombres", nombreHong="Ana", nombreChung="Luis")
    return estado


def hacer(e, accion, avisos=None, **datos):
    """Aplica una acción; `avisos` recoge lo que se manda a las pantallas."""
    lista = avisos if avisos is not None else []
    return aplicar_evento(
        e, {"accion": accion, **datos},
        broadcast_ganador_cb=lambda *a: lista.append(("ganador", *a)),
        broadcast_alerta_cb=lambda a: lista.append(("alerta", a)),
        broadcast_derrota_cb=lambda *a: lista.append(("derrota", *a)),
    )


def punto(e, juez, lado, pts, nombre="Cuerpo"):
    return hacer(e, "punto_juez", juez=juez, color=lado, pts=pts, nombre=nombre)


def especial(e, lado, pts=2, nombre="Knock Down"):
    return hacer(e, "especial", color=lado, pts=pts, nombre=nombre)


def anular(e, idx, **cambios):
    """Anula una entrada con su firma, como la manda la pantalla de la mesa."""
    h = e["historial"][idx]
    firma = {k: h.get(k) for k in ("juez", "color", "pts", "momento")}
    return hacer(e, "anular_entrada", idx=idx, firma={**firma, **cambios})


# ══════════════════════════════════════════════════════════════════
#  Con qué empieza un combate
# ══════════════════════════════════════════════════════════════════

def test_como_empieza_un_combate():
    e = estado_inicial()
    assert (e["nombreHong"], e["nombreChung"]) == ("Hong", "Chung")
    assert e["numJueces"] == 4 and sorted(e["jueces"]) == ["j1", "j2", "j3", "j4"]
    assert e["segundos"] == e["segundosMax"] == 120
    assert e["ronda"] == "r1" and e["activo"] is False
    assert e["historial"] == [] and e["log"] == []


# ══════════════════════════════════════════════════════════════════
#  El marcador: promedio de los jueces más lo del Juez Central
# ══════════════════════════════════════════════════════════════════

class TestMarcador:
    @por_los_dos_lados
    @pytest.mark.parametrize("n, promedio", [(2, 4.5), (3, 3.0), (4, 2.3)])
    def test_los_jueces_se_promedian(self, e, lado, rival, n, promedio):
        hacer(e, "set_num_jueces", numJueces=n)
        for _ in range(3):
            punto(e, "j1", lado, 3)
        m = calcular_marcador(e)
        # 9 puntos entre los jueces que cuentan. Con cuatro da 2,25, y el acta
        # guarda 2,3: lo que vio todo el mundo en la pantalla.
        assert m[f"esq_{lado}"] == m[f"total_{lado}"] == promedio
        assert m[f"esq_{rival}"] == m[f"total_{rival}"] == 0

    @por_los_dos_lados
    @pytest.mark.parametrize("n", [2, 3, 4])
    def test_lo_del_juez_central_vale_entero(self, e, lado, rival, n):
        # No se promedia: un derribo son 2 puntos con dos jueces o con cuatro.
        hacer(e, "set_num_jueces", numJueces=n)
        especial(e, lado)
        hacer(e, "kyonggo", color=lado)
        m = calcular_marcador(e)
        assert m[f"esq_{lado}"] == 0 and m[f"total_{lado}"] == 1.5
        assert m[f"total_{rival}"] == 0

    @pytest.mark.parametrize("puntos, central, se_ve", [
        # Con cuatro jueces, cada punto suelto vale un cuarto.
        (1, 0, 0.3), (2, 0, 0.5), (3, 0, 0.8), (4, 0, 1.0), (5, 0, 1.3), (7, 0, 1.8),
        (9, 0, 2.3), (9, -0.5, 1.8), (9, -2, 0.3),
        # Por debajo de cero también se aleja del cero: −0,25 se ve −0,3.
        (1, -0.5, -0.3), (1, -1, -0.8), (1, -2.5, -2.3),
    ])
    def test_el_acta_redondea_como_la_pantalla(self, e, puntos, central, se_ve):
        e["jueces"]["j1"]["hong"], e["arbHong"] = puntos, central
        assert calcular_marcador(e)["total_hong"] == se_ve

    @por_los_dos_lados
    def test_un_juez_que_deja_de_contar_se_lleva_sus_puntos(self, e, lado, rival):
        punto(e, "j1", lado, 2)
        punto(e, "j4", lado, 2)
        hacer(e, "set_num_jueces", numJueces=3)
        assert calcular_marcador(e)[f"esq_{lado}"] == 0.7  # 2 entre 3, sin j4
        # Y si vuelve a contar, sus puntos siguen ahí.
        hacer(e, "set_num_jueces", numJueces=4)
        assert calcular_marcador(e)[f"esq_{lado}"] == 1.0

    @pytest.mark.parametrize("pedidos, quedan", [(1, 2), (2, 2), (3, 3), (4, 4), (9, 4)])
    def test_entre_dos_y_cuatro_jueces(self, e, pedidos, quedan):
        hacer(e, "set_num_jueces", numJueces=pedidos)
        assert e["numJueces"] == quedan

    @por_los_dos_lados
    def test_deshacer_quita_el_ultimo_punto_de_ese_juez(self, e, lado, rival):
        punto(e, "j1", lado, 1)
        punto(e, "j1", lado, 3)
        punto(e, "j2", lado, 2)
        hacer(e, "deshacer_juez", juez="j1", color=lado)
        assert e["jueces"]["j1"][lado] == 1 and e["jueces"]["j2"][lado] == 2
        assert [h["pts"] for h in e["historial"]] == [1, 2]
        # Y también cuando el suyo es el último de todos.
        punto(e, "j2", lado, 3)
        hacer(e, "deshacer_juez", juez="j2", color=lado)
        assert e["jueces"]["j2"][lado] == 2 and len(e["historial"]) == 2
        # Sin nada que deshacer no pasa nada.
        hacer(e, "deshacer_juez", juez="j3", color=lado)
        hacer(e, "deshacer_juez", juez="j1", color=rival)
        assert len(e["historial"]) == 2
        vacio = estado_inicial()
        hacer(vacio, "deshacer_juez", juez="j1", color=lado)
        hacer(vacio, "deshacer_arbitro", color=lado)
        assert vacio == estado_inicial()


# ══════════════════════════════════════════════════════════════════
#  Las faltas: KyongGo y GamJeum
# ══════════════════════════════════════════════════════════════════

class TestFaltas:
    @por_los_dos_lados
    def test_cada_kyonggo_resta_medio_punto(self, e, lado, rival):
        for n in range(1, 6):
            hacer(e, "kyonggo", color=lado)
            assert e[KYONGGO[lado]] == n and e[ARBITRO[lado]] == -0.5 * n
        # Con cinco se sigue peleando.
        assert e["ganadorManualColor"] == ""
        assert e[KYONGGO[rival]] == e[ARBITRO[rival]] == 0
        assert e["historial"][-1]["nombre"] == "KyongGo #5 (−0.5)"
        assert e["historial"][-1]["esKyongGo"] is True

    @por_los_dos_lados
    def test_al_sexto_kyonggo_queda_descalificado(self, e, lado, rival):
        avisos = []
        hacer(e, "crono_start")
        for _ in range(6):
            hacer(e, "kyonggo", avisos, color=lado)
        motivo = "Descalificación del oponente — 6 advertencias (KyongGo)"
        assert avisos == [
            ("derrota", NOMBRE[lado], "6 advertencias (KyongGo)"),
            ("ganador", NOMBRE[rival], rival, motivo),
        ]
        assert e["ganadorManualColor"] == e["ganadorPendienteColor"] == rival
        assert e["ganadorManualMotivo"] == e["ganadorPendienteMotivo"] == motivo
        assert e["ganadorPendienteNombre"] == NOMBRE[rival]
        assert e["ganadorPendienteCierre"] is True and e["activo"] is False
        # La decisión queda en el historial, a nombre del que gana y sin puntos.
        assert e["historial"][-1]["esDecision"] is True
        assert (e["historial"][-1]["color"], e["historial"][-1]["pts"]) == (rival, 0)

    @por_los_dos_lados
    def test_cada_gamjeum_resta_un_punto(self, e, lado, rival):
        for n in (1, 2):
            hacer(e, "gamjeum", color=lado)
            assert e[GAMJEUM[lado]] == n and e[ARBITRO[lado]] == -n
        assert e["ganadorManualColor"] == ""
        assert e[GAMJEUM[rival]] == e[ARBITRO[rival]] == 0
        assert e["historial"][-1]["nombre"] == "GamJeum #2"
        assert e["historial"][-1]["esGamJeum"] is True

    @por_los_dos_lados
    def test_al_tercer_gamjeum_queda_descalificado(self, e, lado, rival):
        avisos = []
        for _ in range(3):
            hacer(e, "gamjeum", avisos, color=lado)
        assert avisos[0] == ("derrota", NOMBRE[lado], "3 GamJeum")
        assert avisos[1][:3] == ("ganador", NOMBRE[rival], rival)
        assert e["ganadorManualColor"] == rival

    @por_los_dos_lados
    def test_las_dos_faltas_no_se_mezclan(self, e, lado, rival):
        # Cinco advertencias y dos faltas: ninguna llega a su tope.
        for _ in range(5):
            hacer(e, "kyonggo", color=lado)
        for _ in range(2):
            hacer(e, "gamjeum", color=lado)
        assert e["ganadorManualColor"] == ""
        assert e[ARBITRO[lado]] == -4.5
        assert calcular_marcador(e)[f"total_{lado}"] == -4.5  # el marcador baja de cero

    @por_los_dos_lados
    def test_deshacer_devuelve_los_puntos_y_la_cuenta(self, e, lado, rival):
        especial(e, lado)
        hacer(e, "gamjeum", color=lado)
        hacer(e, "kyonggo", color=lado)
        hacer(e, "kyonggo", color=rival)
        # Cada «deshacer» quita lo último de ESE lado, sea lo que sea.
        hacer(e, "deshacer_arbitro", color=lado)
        assert e[KYONGGO[lado]] == 0 and e[ARBITRO[lado]] == 1
        hacer(e, "deshacer_arbitro", color=lado)
        assert e[GAMJEUM[lado]] == 0 and e[ARBITRO[lado]] == 2
        hacer(e, "deshacer_arbitro", color=lado)
        assert e[ARBITRO[lado]] == 0
        hacer(e, "deshacer_arbitro", color=lado)  # ya no queda nada suyo
        assert e[KYONGGO[rival]] == 1 and e[ARBITRO[rival]] == -0.5
        assert len(e["historial"]) == 1


# ══════════════════════════════════════════════════════════════════
#  Anular una entrada concreta desde la mesa
# ══════════════════════════════════════════════════════════════════

class TestAnular:
    @por_los_dos_lados
    def test_cada_clase_de_entrada_se_revierte(self, e, lado, rival):
        punto(e, "j2", lado, 3)
        especial(e, lado)
        hacer(e, "kyonggo", color=lado)
        hacer(e, "gamjeum", color=lado)
        punto(e, "j1", rival, 1)
        assert e[ARBITRO[lado]] == 0.5  # +2 −0.5 −1
        anular(e, 3)  # el GamJeum
        assert e[GAMJEUM[lado]] == 0 and e[ARBITRO[lado]] == 1.5
        anular(e, 2)  # el KyongGo
        assert e[KYONGGO[lado]] == 0 and e[ARBITRO[lado]] == 2
        anular(e, 1)  # el especial
        assert e[ARBITRO[lado]] == 0
        anular(e, 0)  # el punto del juez
        assert e["jueces"]["j2"][lado] == 0
        # Lo del otro lado no se ha movido.
        assert e["jueces"]["j1"][rival] == 1 and len(e["historial"]) == 1
        assert "ANULADO por el JC" in e["log"][0]["txt"]

    @por_los_dos_lados
    @pytest.mark.parametrize("falta, cuenta", [("kyonggo", KYONGGO), ("gamjeum", GAMJEUM)])
    def test_anular_o_deshacer_una_falta_deja_las_otras(self, e, lado, rival, falta, cuenta):
        for _ in range(2):
            hacer(e, falta, color=lado)
        anular(e, 0)
        assert e[cuenta[lado]] == 1 and len(e["historial"]) == 1
        hacer(e, falta, color=lado)
        hacer(e, "deshacer_arbitro", color=lado)
        assert e[cuenta[lado]] == 1 and e[ARBITRO[lado]] == e["historial"][0]["pts"]

    @pytest.mark.parametrize("cambio", [
        {"juez": "j2"}, {"color": "chung"}, {"pts": 1}, {"momento": "otro"},
    ])
    def test_si_la_firma_no_es_la_suya_no_se_anula(self, e, cambio):
        punto(e, "j1", "hong", 2)
        anular(e, 0, **cambio)
        assert e["jueces"]["j1"]["hong"] == 2 and len(e["historial"]) == 1

    @pytest.mark.parametrize("idx", [None, "uno", -1, 1, 50])
    def test_un_indice_que_no_existe_no_hace_nada(self, e, idx):
        punto(e, "j1", "hong", 2)
        hacer(e, "anular_entrada", idx=idx)
        assert len(e["historial"]) == 1

    @pytest.mark.parametrize("decision", ["declarar_ganador", "descalificar"])
    def test_una_decision_no_se_anula_por_aqui(self, e, decision):
        hacer(e, decision, color="hong")
        antes = copy.deepcopy(e)
        assert e["historial"][-1]["esDecision"] is True
        anular(e, len(e["historial"]) - 1)
        assert e == antes

    @pytest.mark.parametrize("rareza", [{"color": "verde"}, {"juez": "nadie"}])
    def test_una_entrada_que_no_se_entiende_se_deja_como_esta(self, e, rareza):
        punto(e, "j1", "hong", 2)
        e["historial"][0].update(rareza)
        anular(e, 0)
        assert len(e["historial"]) == 1 and e["jueces"]["j1"]["hong"] == 2


# ══════════════════════════════════════════════════════════════════
#  El Punto de Oro
# ══════════════════════════════════════════════════════════════════

class TestPuntoDeOro:
    @por_los_dos_lados
    @pytest.mark.parametrize("quien", ["j3", "arbitro"])
    def test_espera_al_juez_central_y_da_la_victoria(self, e, lado, rival, quien):
        avisos = []
        punto(e, "j1", rival, 3)  # aunque vaya perdiendo
        hacer(e, "ronda", ronda="oro")
        hacer(e, "crono_start")
        if quien == "arbitro":
            especial(e, lado)
        else:
            punto(e, quien, lado, 2)
        assert e["oroPendienteAprobacion"] is True and e["activo"] is False
        assert (e["oroGanadorNombre"], e["oroGanadorColor"]) == (NOMBRE[lado], lado)
        assert calcular_marcador(e)[f"total_{lado}"] == 0, "sin aprobar no suma"

        # Mientras espera, un segundo punto no entra ni cambia de ganador.
        punto(e, "j1", rival, 1)
        especial(e, rival)
        assert e["oroGanadorColor"] == lado and len(e["historial"]) == 1

        hacer(e, "aprobar_oro", avisos)
        assert avisos == [("ganador", NOMBRE[lado], lado)]
        assert e["ganadorManualColor"] == lado
        assert e["ganadorManualMotivo"] == "Punto de Oro"
        m = calcular_marcador(e)
        assert m[f"total_{lado}"] == (2 if quien == "arbitro" else 0.5)
        assert e["historial"][-1]["ronda"] == "oro"

    def test_aprobar_o_rechazar_sin_nada_en_espera_no_hace_nada(self, e):
        hacer(e, "ronda", ronda="oro")
        antes = len(e["log"])
        hacer(e, "aprobar_oro")
        hacer(e, "rechazar_oro")
        assert e["ganadorManualColor"] == "" and len(e["log"]) == antes

    @por_los_dos_lados
    def test_descalificar_con_un_punto_en_espera(self, e, lado, rival):
        # Quien esperaba el Punto de Oro es descalificado: gana el otro y ya no
        # queda nada por aprobar.
        hacer(e, "ronda", ronda="oro")
        punto(e, "j1", lado, 1)
        hacer(e, "descalificar", color=lado)
        assert e["ganadorManualColor"] == rival and e["oroPendienteAprobacion"] is False
        hacer(e, "aprobar_oro")
        assert e["ganadorManualColor"] == rival and calcular_marcador(e)[f"total_{lado}"] == 0

    @por_los_dos_lados
    def test_las_faltas_en_la_ronda_de_oro_cuentan_igual(self, e, lado, rival):
        # No esperan a nadie: restan y descalifican como en las demás rondas.
        hacer(e, "ronda", ronda="oro")
        hacer(e, "kyonggo", color=lado)
        assert e[ARBITRO[lado]] == -0.5 and e["oroPendienteAprobacion"] is False
        for _ in range(3):
            hacer(e, "gamjeum", color=lado)
        assert e["ganadorManualColor"] == rival


# ══════════════════════════════════════════════════════════════════
#  La superioridad técnica: doce puntos
# ══════════════════════════════════════════════════════════════════

class TestSuperioridad:
    @por_los_dos_lados
    def test_avisa_justo_en_doce_y_no_antes(self, e, lado, rival):
        avisos = []
        hacer(e, "crono_start")
        hacer(e, "kyonggo", avisos, color=lado)
        for _ in range(6):
            hacer(e, "especial", avisos, color=lado, pts=2, nombre="x")
        assert avisos == [] and e["activo"] is True  # 11,5
        hacer(e, "kyonggo", avisos, color=rival)  # el rival baja medio punto: 12,0
        (tipo, alerta), = avisos
        assert tipo == "alerta"
        assert alerta == e["alerta12Data"] == {
            lado: "11.5", rival: "-0.5",
            "lider": lado.capitalize(), "diferencia": "12.0",
            "motivo": "Superioridad técnica",
        }
        assert e["activo"] is False, "el combate se para hasta que decida la mesa"

    def test_avisa_pero_no_acaba_el_combate(self, e):
        for _ in range(6):
            especial(e, "hong")
        assert e["ganadorManualColor"] == "", "lo decide el Juez Central"

    def test_solo_avisa_una_vez_por_combate(self, e):
        for _ in range(6):
            especial(e, "hong")
        hacer(e, "cerrar_alerta12")
        avisos = []
        hacer(e, "especial", avisos, color="hong", pts=2, nombre="x")
        assert avisos == [] and e["alerta12Data"] is None
        hacer(e, "cerrar_alerta12")  # sin alerta abierta no hace nada
        # Con el marcador a cero vuelve a poder avisar.
        hacer(e, "reset")
        for _ in range(6):
            hacer(e, "especial", avisos, color="hong", pts=2, nombre="x")
        assert len(avisos) == 1

    def test_un_punto_de_oro_aprobado_la_cierra(self, e):
        for _ in range(6):
            especial(e, "hong")
        hacer(e, "deshacer_arbitro", color="hong")  # con la alerta abierta, no entra
        hacer(e, "cerrar_alerta12")
        hacer(e, "reset")
        hacer(e, "kyonggo", color="hong")
        for _ in range(6):
            especial(e, "hong")
        hacer(e, "ronda", ronda="oro")
        punto(e, "j1", "chung", 1)
        hacer(e, "kyonggo", color="chung")  # llega a doce con el punto en espera
        assert e["alerta12Data"] is not None
        hacer(e, "aprobar_oro")
        assert e["alerta12Data"] is None and e["ganadorManualColor"] == "chung"

    def test_descalificar_o_declarar_ganador_la_cierran(self, e):
        for accion, datos in (
            ("descalificar", {"color": "hong", "razon": "No presentación"}),
            ("declarar_ganador", {"color": "hong", "motivo": "Superioridad técnica"}),
        ):
            hacer(e, "reset")
            for _ in range(6):
                especial(e, "hong")
            hacer(e, accion, **datos)
            assert e["alerta12Data"] is None and e["ganadorManualColor"] != ""


# ══════════════════════════════════════════════════════════════════
#  Decidir, descalificar y cerrar
# ══════════════════════════════════════════════════════════════════

class TestCierre:
    @por_los_dos_lados
    def test_declarar_ganador(self, e, lado, rival):
        avisos = []
        hacer(e, "crono_start")
        hacer(e, "declarar_ganador", avisos, color=lado)
        assert avisos == [("ganador", NOMBRE[lado], lado, "Decisión del Juez Central")]
        assert e["ganadorManualColor"] == lado and e["activo"] is False
        assert e["historial"][-1]["esDecision"] is True
        hacer(e, "cerrar_ganador")
        # Se cierra el aviso; el resultado se queda.
        assert e["ganadorPendienteCierre"] is False and e["ganadorPendienteNombre"] == ""
        assert e["ganadorManualColor"] == lado
        antes = len(e["log"])
        hacer(e, "cerrar_ganador")
        assert len(e["log"]) == antes, "cerrarlo dos veces no hace nada"

    @por_los_dos_lados
    def test_descalificar_sin_motivo_lo_firma_el_juez_central(self, e, lado, rival):
        avisos = []
        hacer(e, "descalificar", avisos, color=lado)
        assert avisos[0] == ("derrota", NOMBRE[lado], "Decisión del Juez Central")
        assert e["ganadorManualColor"] == rival

    @por_los_dos_lados
    def test_el_aviso_de_descalificado_se_cierra_antes_que_el_del_ganador(self, e, lado, rival):
        hacer(e, "descalificar", color=lado, razon="No presentación")
        assert e["derrotaData"] == {"perdedor": NOMBRE[lado], "razon": "No presentación"}
        hacer(e, "cerrar_derrota")
        assert e["derrotaData"] is None
        assert e["ganadorPendienteCierre"] is True and e["ganadorPendienteNombre"] == NOMBRE[rival]

    def test_al_cerrar_el_ganador_no_queda_el_de_descalificado(self, e):
        hacer(e, "descalificar", color="hong")
        hacer(e, "cerrar_ganador")
        assert e["derrotaData"] is None

    @pytest.mark.parametrize("accion", ["declarar_ganador", "descalificar"])
    def test_sin_un_lado_valido_no_se_decide_nada(self, e, accion):
        hacer(e, accion, color="verde")
        assert e["ganadorManualColor"] == "" and e["historial"] == []

    def test_reset_deja_todo_a_cero_menos_la_duracion(self, e):
        hacer(e, "crono_reset", segundosMax=60)
        hacer(e, "set_num_jueces", numJueces=2)
        hacer(e, "ronda", ronda="oro")
        punto(e, "j1", "hong", 1)
        hacer(e, "reset")
        limpio = estado_inicial()
        limpio.update(segundos=60, segundosMax=60, log=e["log"])
        assert e == limpio and [x["txt"] for x in e["log"]] == ["↺ Reset"]


# ══════════════════════════════════════════════════════════════════
#  Cronómetro, nombres y rondas
# ══════════════════════════════════════════════════════════════════

class TestCronometroYNombres:
    @pytest.mark.parametrize("pedido, queda", [
        (30, 30), (90, 90), (1, 10), (99999, 3600), (0, 120), (-3, 120), (None, 120),
    ])
    def test_cambiar_la_duracion(self, e, pedido, queda):
        hacer(e, "crono_start")
        hacer(e, "crono_reset", segundosMax=pedido)
        assert e["segundos"] == e["segundosMax"] == queda and e["activo"] is False

    def test_con_un_segundo_todavia_arranca(self, e):
        hacer(e, "crono_seg", segundos=1)
        hacer(e, "crono_start")
        assert e["activo"] is True

    def test_poner_los_segundos(self, e):
        hacer(e, "crono_seg", segundos=45, activo=True)
        assert (e["segundos"], e["activo"]) == (45, True)
        hacer(e, "crono_seg", segundos=999)
        assert (e["segundos"], e["activo"]) == (120, True), "nunca pasa de la duración"
        hacer(e, "crono_seg", segundos="nada", activo=False)
        assert (e["segundos"], e["activo"]) == (120, False)

    def test_los_nombres(self, e):
        hacer(e, "nombres", nombreHong="A" * 80, nombreChung="")
        assert e["nombreHong"] == "A" * 60 and e["nombreChung"] == "Chung"
        hacer(e, "nombres", nombreHong=None, nombreChung="L" * 80)
        assert (e["nombreHong"], e["nombreChung"]) == ("Hong", "L" * 60)
        hacer(e, "set_nombre_juez", juez="j2", nombre="B" * 50)
        hacer(e, "set_nombre_juez", juez="j9", nombre="nadie")
        assert e["nombresJueces"] == {"j1": "", "j2": "B" * 40, "j3": "", "j4": ""}

    def test_cambiar_de_ronda(self, e):
        for ronda in ("r2", "oro", "r1"):
            hacer(e, "ronda", ronda=ronda)
            assert e["ronda"] == ronda and e["log"][0]["txt"] == f"🔢 Ronda: {ronda}"
        punto(e, "j1", "hong", 1)
        assert e["historial"][0]["ronda"] == "r1"


# ══════════════════════════════════════════════════════════════════
#  Lo que no se entiende, y los topes
# ══════════════════════════════════════════════════════════════════

class TestLimites:
    @pytest.mark.parametrize("juez", ["jx", "j5", "pantalla", "", None])
    def test_quien_no_es_juez_de_esquina_no_puntua(self, e, juez):
        punto(e, juez, "hong", 2)
        assert e["historial"] == [] and calcular_marcador(e)["total_hong"] == 0

    @pytest.mark.parametrize("pts, entra", [
        (0, None), (10, 10), (10.5, None), (0.5, 0.5), ("2", 2), (2.0, 2), (None, None),
    ])
    def test_que_puntos_se_aceptan(self, e, pts, entra):
        punto(e, "j1", "hong", pts)
        assert [h["pts"] for h in e["historial"]] == ([] if entra is None else [entra])

    @pytest.mark.parametrize("accion", ["punto_juez", "especial", "no_existe"])
    def test_sin_puntos_o_sin_sentido_no_hace_nada(self, e, accion):
        antes = {**e}
        hacer(e, accion, juez="j1", color="hong")
        assert e == antes and e["historial"] == []

    def test_el_historial_y_el_registro_tienen_tope(self, e):
        for i in range(311):
            assert punto(e, "j1", "hong" if i % 2 else "chung", 1, nombre=f"p{i}") is e
        assert len(e["historial"]) == 200 and len(e["log"]) == 300
        # Se pierde lo más viejo, y el marcador no se resiente.
        assert e["historial"][-1]["nombre"] == "p310"
        assert e["jueces"]["j1"] == {"hong": 155, "chung": 156}

    def test_los_textos_se_recortan(self, e):
        punto(e, "j1", "hong", 1, nombre="C" * 90)
        especial(e, "hong", nombre="C" * 90)
        assert [h["nombre"] for h in e["historial"]] == ["C" * 60] * 2
        hacer(e, "declarar_ganador", color="hong", motivo="  " + "M" * 90)
        assert e["ganadorManualMotivo"] == "M" * 80
        otro = estado_inicial()
        hacer(otro, "descalificar", color="hong", razon="R" * 90)
        assert otro["ganadorManualMotivo"] == "Descalificación del oponente — " + "R" * 80


# ══════════════════════════════════════════════════════════════════
#  Lo que se guarda en el acta
# ══════════════════════════════════════════════════════════════════

class TestActa:
    def test_por_puntos(self, e):
        hacer(e, "set_num_jueces", numJueces=3)
        hacer(e, "crono_reset", segundosMax=90)
        punto(e, "j1", "hong", 3)
        punto(e, "j2", "hong", 2)
        punto(e, "j3", "chung", 1)
        especial(e, "chung")
        hacer(e, "kyonggo", color="chung")
        hacer(e, "gamjeum", color="hong")
        hacer(e, "ronda", ronda="r2")
        acta = guardar_combate_snapshot(e)
        detalle = acta.pop("jueces_detalle")
        assert acta.pop("historial_completo") == e["historial"]
        assert acta == {
            "nombre_hong": "Ana", "nombre_chung": "Luis",
            "marcador_hong": 0.7, "marcador_chung": 1.8,
            "esq_hong": 1.7, "esq_chung": 0.3,
            "arb_hong": -1, "arb_chung": 1.5,
            "kyong_hong": 0, "kyong_chung": 1,
            "faltas_hong": 1, "faltas_chung": 0,
            "num_jueces": 3, "duracion_segundos": 90, "ronda_final": "r2",
            "ganador_manual": None, "motivo_ganador": None,
        }
        assert detalle["jueces"] == e["jueces"] and detalle["log"] == e["log"]
        assert detalle["resultado"] == {"ganador_manual": None, "motivo": None}

    def test_por_decision(self, e):
        hacer(e, "declarar_ganador", color="chung", motivo="Superioridad técnica")
        acta = guardar_combate_snapshot(e)
        assert (acta["ganador_manual"], acta["motivo_ganador"]) == ("chung", "Superioridad técnica")
        assert acta["jueces_detalle"]["resultado"] == {
            "ganador_manual": "chung", "motivo": "Superioridad técnica",
        }

    def test_es_una_copia(self, e):
        # Lo guardado no cambia si el tatami sigue con otro combate.
        punto(e, "j1", "hong", 1)
        acta = guardar_combate_snapshot(e)
        hacer(e, "reset")
        assert len(acta["historial_completo"]) == 1
        assert acta["jueces_detalle"]["jueces"]["j1"]["hong"] == 1

    def test_cada_entrada_dice_quien_y_cuando(self, e):
        hacer(e, "punto_juez", juez="j1", color="hong", pts=1, nombre="Cuerpo",
              juez_nombre="Marta", juez_email="marta@prueba.test",
              juez_asignacion="Juez 1", juez_rol="j1", juez_acceso="asignacion")
        h = e["historial"][0]
        assert (h["juez_nombre"], h["juez_asignacion"]) == ("Marta", "Juez 1")
        assert h["tiempo"] == 120 and h["momento"].endswith("+00:00")
        assert e["log"][0]["txt"] == "🔴 Cuerpo +1 · Juez 1: Marta <marta@prueba.test>"
        punto(e, "j2", "chung", 3, nombre="Giro")
        assert e["log"][0]["txt"] == "🔵 Giro +3 · j2: j2"
