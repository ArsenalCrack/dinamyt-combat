"""
El reglamento de combate de taekwondo, tal como lo aplica el motor por rondas.

Los números salen de las reglas de WT (PLAN-MULTIARTE, «Taekwondo, el combate», en
el repo `dinamyt`). Al final se juega otro reglamento por rondas, inventado: lo que
de WT siguiera escrito en el código saldría ahí.

El tiempo entre un toque y otro lo pone la prueba, así que nada espera de verdad.
"""

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

from app.engine import combate_rondas_engine as motor  # noqa: E402
from app.reglamentos import REGLAMENTOS  # noqa: E402

por_los_dos_lados = pytest.mark.parametrize(
    "lado, rival", [("hong", "chung"), ("chung", "hong")]
)
NOMBRE = {"hong": "Ana", "chung": "Luis"}


class Combate:
    """Un combate que se juega tocando lo mismo que en el tatami."""

    def __init__(self, monkeypatch, reglamento="taekwondo-wt"):
        self.ms, self.avisos = 1_000_000, []
        monkeypatch.setattr(motor, "_ahora_ms", lambda: self.ms)
        self.e = motor.estado_inicial(reglamento)
        self.hacer("nombres", nombreHong="Ana", nombreChung="Luis")

    def hacer(self, accion, **datos):
        return motor.aplicar_evento(
            self.e, {"accion": accion, **datos},
            broadcast_ganador_cb=lambda *a: self.avisos.append(("ganador", *a)),
            broadcast_alerta_cb=lambda a: self.avisos.append(("alerta", a)),
            broadcast_derrota_cb=lambda *a: self.avisos.append(("derrota", *a)),
        )

    def marca(self, juez, lado, pts, **mas):
        """Un juez toca su celular."""
        self.hacer("punto_juez", juez=juez, color=lado, pts=pts, juez_nombre=f"Sr. {juez}",
                   juez_asignacion=f"Juez {juez[1:]}", juez_email=f"{juez}@prueba.test", **mas)

    def punto(self, lado, pts, jueces=("j1", "j2")):
        """Un punto de verdad: lo ven esos jueces. Después pasa un rato."""
        for juez in jueces:
            self.marca(juez, lado, pts)
        self.ms += 5000

    def falta(self, lado, veces=1, **mas):
        for _ in range(veces):
            self.hacer("gamjeum", color=lado, **mas)

    def empieza(self):
        self.hacer("crono_start")
        return self

    def se_acaba(self):
        """El reloj llega a cero, como lo deja el servidor."""
        self.e.update(segundos=0, activo=False)
        motor.fin_del_tiempo(self.e)

    def ronda(self, lado, pts=2):
        """Una ronda entera que gana ese lado, hasta dejar lista la siguiente."""
        self.empieza()
        self.punto(lado, pts)
        self.se_acaba()
        self.hacer("cerrar_ronda")
        self.hacer("saltar_descanso")

    def anula(self, idx, **cambios):
        h = self.e["historial"][idx]
        firma = {k: h[k] for k in ("juez", "color", "pts", "momento")}
        self.hacer("anular_entrada", idx=idx, firma={**firma, **cambios})

    @property
    def marcador(self):
        return tuple(self.e["cuentas"][lado]["puntos"] for lado in ("hong", "chung"))

    @property
    def faltas(self):
        return tuple(self.e["cuentas"][lado]["faltas"] for lado in ("hong", "chung"))

    @property
    def ganadas(self):
        return self.e["ganadas"]["hong"], self.e["ganadas"]["chung"]

    @property
    def parada(self):
        """Por qué está parada la ronda y quién se la lleva, o None si no lo está."""
        c = self.e["cierre"]
        assert (c is not None) == (self.e["fase"] == "cierre")
        assert not (c and self.e["activo"]), "con la ronda parada, el reloj también"
        return c and (c["motivo"], c["ganador"], c["por"])


@pytest.fixture()
def c(monkeypatch):
    return Combate(monkeypatch)


@pytest.fixture()
def en_marcha(c):
    return c.empieza()


# ══════════════════════════════════════════════════════════════════
#  Con qué empieza
# ══════════════════════════════════════════════════════════════════

def test_como_empieza_un_combate():
    e = motor.estado_inicial("taekwondo-wt")
    assert (e["reglamento"], e["nombreHong"], e["nombreChung"]) == ("taekwondo-wt", "Hong", "Chung")
    assert (e["numJueces"], e["nombresJueces"]) == (3, {"j1": "", "j2": "", "j3": ""})
    assert (e["ronda"], e["fase"], e["empezada"]) == ("r1", "ronda", False)
    assert (e["segundos"], e["segundosMax"], e["activo"]) == (120, 120, False)
    assert e["cuentas"] == {k: {"puntos": 0, "giro": 0, "faltas": 0} for k in ("hong", "chung")}
    assert (e["ganadas"], e["rondas"], e["historial"]) == ({"hong": 0, "chung": 0}, [], [])
    assert e["ganadorManualColor"] == "" and motor.falta_para_guardar(e) is None


# ══════════════════════════════════════════════════════════════════
#  Un punto es de dos jueces
# ══════════════════════════════════════════════════════════════════

class TestPuntos:
    @por_los_dos_lados
    @pytest.mark.parametrize("pts, nombre, giro", [
        (1, "PUÑO AL PETO", False), (2, "PATADA AL PETO", False), (3, "PATADA A LA CABEZA", False),
        (4, "GIRO AL PETO", True), (6, "GIRO A LA CABEZA", True),
    ])
    def test_dos_jueces_dan_un_punto(self, en_marcha, lado, rival, pts, nombre, giro):
        c = en_marcha
        c.e["segundos"] = 95
        c.marca("j1", lado, pts)
        assert c.marcador == (0, 0) and c.e["historial"] == []
        c.e["segundos"] = 94
        c.marca("j3", lado, pts)
        assert (c.e["cuentas"][lado]["puntos"], c.e["cuentas"][rival]["puntos"]) == (pts, 0)
        assert c.e["cuentas"][lado]["giro"] == (pts if giro else 0)
        (h,) = c.e["historial"]
        assert (h["juez"], h["color"], h["pts"], h["nombre"], h["giro"]) == (
            "esquinas", lado, pts, nombre, giro)
        # Dice qué jueces lo dieron y en qué segundo lo marcó el primero.
        assert (h["jueces"], h["juez_nombre"], h["juez_asignacion"], h["juez_rol"]) == (
            ["j1", "j3"], "Sr. j1, Sr. j3", "Juez 1, Juez 3", "j1, j3")
        assert (h["ronda"], h["tiempo"]) == ("r1", 95)
        emoji = {"hong": "🔴", "chung": "🔵"}[lado]
        assert c.e["log"][0]["txt"] == f"{emoji} {nombre} +{pts} · Juez 1, Juez 3"
        assert c.e["log"][0]["color"] == lado

    def test_el_tercero_confirma_y_no_suma_otra_vez(self, en_marcha):
        c = en_marcha
        for juez in ("j2", "j1", "j3"):
            c.marca(juez, "hong", 3)
        assert c.marcador == (3, 0)
        (h,) = c.e["historial"]
        assert (h["jueces"], h["juez_nombre"]) == (["j1", "j2", "j3"], "Sr. j1, Sr. j2, Sr. j3")
        assert len(c.e["toques"]) == 1

    def test_uno_solo_no_basta_y_queda_a_la_vista(self, en_marcha):
        c = en_marcha
        c.marca("j1", "chung", 2)
        assert c.marcador == (0, 0)
        (toque,) = c.e["toques"]
        assert (toque["color"], toque["pts"], list(toque["jueces"]), toque["vale"]) == (
            "chung", 2, ["j1"], False)

    @pytest.mark.parametrize("ms, vale", [(0, True), (1500, True), (1501, False)])
    def test_cuanto_tiempo_tienen_para_coincidir(self, en_marcha, ms, vale):
        c = en_marcha
        c.marca("j1", "hong", 2)
        c.ms += ms
        c.marca("j2", "hong", 2)
        assert c.marcador == ((2, 0) if vale else (0, 0))

    @pytest.mark.parametrize("otro", [("hong", 3), ("chung", 2)])
    def test_tienen_que_marcar_lo_mismo(self, en_marcha, otro):
        c = en_marcha
        c.marca("j1", "hong", 2)
        c.marca("j2", *otro)
        assert c.marcador == (0, 0) and len(c.e["toques"]) == 2

    def test_un_juez_no_coincide_consigo_mismo(self, en_marcha):
        c = en_marcha
        c.marca("j1", "hong", 2)
        c.marca("j1", "hong", 2)
        assert c.marcador == (0, 0)
        # Pero dos patadas seguidas, vistas por los dos, son dos puntos.
        c.marca("j2", "hong", 2)
        c.marca("j2", "hong", 2)
        assert c.marcador == (4, 0) and [len(t["jueces"]) for t in c.e["toques"]] == [2, 2]

    def test_un_mensaje_que_tarda_no_se_queda_fuera(self, en_marcha):
        c = en_marcha
        c.marca("j1", "hong", 2)
        c.ms += 7000
        # Lo pulsó un segundo después del primero; el mensaje tardó seis.
        c.marca("j2", "hong", 2, pulsado=c.ms - 6000)
        assert c.marcador == (2, 0)
        # Y al revés: primero llega el que se pulsó más tarde.
        c.marca("j1", "chung", 3)
        c.marca("j2", "chung", 3, pulsado=c.ms - 1400)
        assert c.marcador == (2, 3)

    @pytest.mark.parametrize("pulsado", ["x", None, [], float("inf"), float("nan"), 9e15])
    def test_una_hora_que_no_se_entiende_es_ahora(self, en_marcha, pulsado):
        c = en_marcha
        c.marca("j1", "hong", 1)
        c.marca("j2", "hong", 1, pulsado=pulsado)
        assert c.marcador == (1, 0)

    @pytest.mark.parametrize("hace, vale", [(11_500, True), (11_501, False)])
    def test_un_toque_perdido_no_llega_a_una_jugada_de_hace_mucho(self, en_marcha, hace, vale):
        c = en_marcha
        c.marca("j1", "hong", 1)
        c.ms += hace
        c.marca("j2", "hong", 1, pulsado=0)
        assert c.marcador == ((1, 0) if vale else (0, 0))

    def test_con_dos_jueces_hacen_falta_los_dos(self, c):
        c.hacer("set_num_jueces", numJueces=2)
        c.empieza()
        c.marca("j3", "hong", 2)
        c.marca("j1", "hong", 2)
        assert c.marcador == (0, 0), "el tercero no está en este combate"
        c.marca("j2", "hong", 2)
        assert c.marcador == (2, 0)

    @pytest.mark.parametrize("datos", [
        {"pts": 5}, {"pts": "2"}, {"pts": None}, {"pts": 2.5}, {"pts": -1}, {"lado": "verde"},
        {"lado": None}, {"juez": "j4"}, {"juez": "arbitro"}, {"juez": None},
    ])
    def test_lo_que_no_es_del_reglamento_no_cuenta(self, en_marcha, datos):
        c = en_marcha
        antes = copy.deepcopy(c.e)
        toque = {"juez": "j1", "lado": "hong", "pts": 2, **datos}
        c.hacer("punto_juez", juez=toque["juez"], color=toque["lado"], pts=toque["pts"])
        assert c.e == antes

    def test_antes_de_empezar_los_toques_son_de_prueba(self, c):
        c.punto("hong", 3, ("j1", "j2", "j3"))
        assert c.marcador == (0, 0) and c.e["historial"] == []
        # Los jueces ven que su celular llega y que coinciden.
        assert [(t["vale"], len(t["jueces"])) for t in c.e["toques"]] == [(True, 3)]
        c.empieza()
        assert c.e["toques"] == [] and c.marcador == (0, 0)
        c.punto("hong", 3)
        assert c.marcador == (3, 0)

    def test_en_el_descanso_no_se_puntua(self, c):
        c.empieza().se_acaba()
        c.hacer("cerrar_ronda", color="hong")
        c.punto("hong", 2)
        assert c.e["toques"] == [] and c.marcador == (0, 0)

    def test_se_guardan_solo_los_ultimos_toques(self, en_marcha):
        c = en_marcha
        for _ in range(60):
            c.marca("j1", "hong", 1)
        assert [t["id"] for t in c.e["toques"]] == list(range(21, 61))


class TestJuezCentral:
    """No puntúa por su cuenta: pone las faltas y corrige lo que acordaron los jueces."""

    @por_los_dos_lados
    def test_añade_el_punto_que_falto(self, en_marcha, lado, rival):
        c = en_marcha
        c.hacer("punto_corregido", color=lado, pts=6, juez_nombre="Rosa", juez_asignacion="Juez Central")
        assert c.e["cuentas"][lado] == {"puntos": 6, "giro": 6, "faltas": 0}
        (h,) = c.e["historial"]
        assert (h["juez"], h["nombre"], h["esCorreccion"], h["juez_nombre"]) == (
            "arbitro", "GIRO A LA CABEZA", True, "Rosa")
        assert c.e["log"][0]["txt"].endswith("GIRO A LA CABEZA +6 · corrección del Juez Central")

    @pytest.mark.parametrize("datos", [{"color": "hong", "pts": 5}, {"color": "verde", "pts": 2}, {}])
    def test_solo_los_puntos_del_reglamento(self, en_marcha, datos):
        en_marcha.hacer("punto_corregido", **datos)
        assert en_marcha.e["historial"] == []

    def test_solo_con_la_ronda_empezada(self, c):
        c.hacer("punto_corregido", color="hong", pts=2)
        assert c.e["historial"] == []
        c.empieza().se_acaba()
        c.hacer("punto_corregido", color="hong", pts=2)
        assert c.marcador == (2, 0), "con el tiempo cumplido todavía se corrige"
        c.hacer("cerrar_ronda")
        c.hacer("punto_corregido", color="hong", pts=2)
        assert c.marcador == (0, 0)

    def test_anula_un_punto(self, en_marcha):
        c = en_marcha
        c.punto("hong", 2)
        c.punto("chung", 4)
        c.anula(0, pts=3)
        assert c.marcador == (2, 4), "sin la firma exacta no se anula nada"
        c.anula(1)
        assert c.marcador == (2, 0) and c.e["cuentas"]["chung"]["giro"] == 0
        assert c.e["log"][0]["txt"] == "🔵 ⛔ ANULADO por el JC: GIRO AL PETO (+4) de Juez 1, Juez 2"

    def test_lo_anulado_no_vuelve_aunque_otro_juez_lo_confirme(self, en_marcha):
        c = en_marcha
        c.marca("j1", "hong", 2)
        c.marca("j2", "hong", 2)
        c.anula(0)
        c.marca("j3", "hong", 2)
        assert c.marcador == (0, 0) and c.e["historial"] == []

    def test_no_anula_ni_decisiones_ni_rondas_cerradas(self, c):
        c.ronda("hong")
        c.empieza()
        assert [h["nombre"] for h in c.e["historial"]] == ["PATADA AL PETO", "Ronda 1: 2–0"]
        for idx in (0, 1):
            c.anula(idx)
        assert len(c.e["historial"]) == 2 and c.ganadas == (1, 0)


# ══════════════════════════════════════════════════════════════════
#  Gam-jeom
# ══════════════════════════════════════════════════════════════════

class TestGamjeom:
    @por_los_dos_lados
    def test_suma_uno_al_rival(self, en_marcha, lado, rival):
        c = en_marcha
        c.falta(lado, 2)
        assert c.e["cuentas"][rival] == {"puntos": 2, "giro": 0, "faltas": 0}
        assert c.e["cuentas"][lado] == {"puntos": 0, "giro": 0, "faltas": 2}
        h = c.e["historial"][1]
        assert (h["juez"], h["color"], h["infractor"], h["pts"], h["esGamJeum"]) == (
            "arbitro", rival, lado, 1, True)
        assert h["nombre"] == f"Gam-jeom #2 · {lado.capitalize()}"
        emoji = {"hong": "🔴", "chung": "🔵"}[lado]
        assert c.e["log"][0]["txt"] == (
            f"{emoji} Gam-jeom #2 — {lado.capitalize()} (+1 {rival.capitalize()})")

    @pytest.mark.parametrize("quedan, final, puntos", [
        (10, True, 2), (0, True, 2), (11, True, 1), (10, False, 1),
    ])
    def test_salir_o_evitar_en_los_ultimos_diez_segundos_son_dos(self, en_marcha, quedan, final, puntos):
        c = en_marcha
        c.e["segundos"] = quedan
        c.falta("hong", final=final)
        assert c.marcador == (0, puntos) and c.faltas == (1, 0), "y cuenta como una sola falta"

    @por_los_dos_lados
    def test_con_cinco_se_pierde_la_ronda_aunque_se_vaya_ganando(self, en_marcha, lado, rival):
        c = en_marcha
        c.punto(lado, 6)
        c.punto(lado, 6)
        c.falta(lado, 4)
        assert c.parada is None and c.e["activo"]
        c.falta(lado)
        assert c.parada == ("faltas", rival, "faltas")
        assert c.e["log"][0]["txt"] == "⏹ Ronda 1: 5 Gam-jeom"
        c.hacer("seguir_ronda")
        assert c.parada, "con cinco faltas no se sigue"
        c.hacer("cerrar_ronda")
        assert c.e["rondas"][0]["ganador"] == rival
        nombre = c.e["historial"][-1]["nombre"]
        puntos = "12–5" if lado == "hong" else "5–12"
        assert nombre == f"Ronda 1: {puntos} ({lado.capitalize()} llegó a 5 Gam-jeom)"

    @por_los_dos_lados
    def test_si_llegan_los_dos_pierde_el_primero(self, en_marcha, lado, rival):
        c = en_marcha
        c.falta(rival, 4)
        c.falta(lado, 5)
        c.falta(rival)
        assert c.faltas == (5, 5) and c.parada == ("faltas", rival, "faltas")

    def test_con_el_tiempo_cumplido_todavia_se_da(self, en_marcha):
        c = en_marcha
        c.falta("hong", 4)
        c.se_acaba()
        assert c.parada == ("tiempo", "chung", "puntos")
        c.falta("hong", final=True)
        assert c.marcador == (0, 6) and c.parada == ("tiempo", "chung", "faltas")

    def test_en_el_descanso_va_a_la_ronda_siguiente(self, c):
        c.empieza().punto("hong", 2)
        c.se_acaba()
        c.hacer("cerrar_ronda")
        assert c.e["segundos"] == 60
        c.e["segundos"] = 5
        c.falta("hong", final=True)
        assert c.marcador == (0, 1), "los segundos del descanso no son los últimos de la ronda"
        assert c.e["rondas"][0]["cuentas"]["hong"]["faltas"] == 0
        c.hacer("saltar_descanso")
        c.empieza()
        assert (c.e["ronda"], c.marcador, c.faltas) == ("r2", (0, 1), (1, 0))

    def test_cinco_en_el_descanso_paran_la_siguiente_al_llegar(self, c):
        c.ronda("hong")
        c.empieza().se_acaba()
        c.hacer("cerrar_ronda", color="chung")
        c.falta("hong", 5)
        assert c.e["fase"] == "descanso"
        c.hacer("saltar_descanso")
        assert c.parada == ("faltas", "chung", "faltas")

    def test_cada_ronda_empieza_sin_faltas(self, c):
        c.empieza().falta("hong", 4)
        c.se_acaba()
        c.hacer("cerrar_ronda")
        c.hacer("saltar_descanso")
        assert c.faltas == (0, 0)
        c.empieza().falta("hong", 4)
        assert c.parada is None

    def test_anularla_quita_el_punto_y_la_falta(self, en_marcha):
        c = en_marcha
        c.falta("chung")
        c.anula(0)
        assert c.marcador == (0, 0) and c.faltas == (0, 0)
        assert c.e["log"][0]["txt"] == "🔴 ⛔ ANULADO por el JC: Gam-jeom #1 · Chung (+1) de arbitro"

    def test_sin_un_lado_valido_no_hay_falta(self, en_marcha):
        en_marcha.falta("verde")
        assert en_marcha.e["historial"] == []


# ══════════════════════════════════════════════════════════════════
#  La ronda: se para sola y la cierra el Juez Central
# ══════════════════════════════════════════════════════════════════

class TestParar:
    def test_se_acaba_el_tiempo(self, en_marcha):
        c = en_marcha
        c.punto("hong", 2)
        c.se_acaba()
        assert c.parada == ("tiempo", "hong", "puntos") and c.e["rondas"] == []
        assert c.e["log"][0]["txt"] == "⏹ Ronda 1: fin del tiempo"
        # Un golpe del último segundo todavía cuenta, y puede cambiar quién gana.
        c.punto("chung", 3)
        assert c.parada == ("tiempo", "chung", "puntos")
        for accion in ("crono_start", "seguir_ronda"):
            c.hacer(accion)
        assert c.parada and not c.e["activo"]

    @por_los_dos_lados
    def test_con_quince_de_diferencia(self, en_marcha, lado, rival):
        c = en_marcha
        c.punto(lado, 6)
        c.punto(lado, 6)
        c.punto(lado, 2)
        assert c.parada is None and c.e["activo"], "catorce no bastan"
        c.punto(lado, 1)
        assert c.parada == ("diferencia", lado, "puntos")
        assert c.e["log"][0]["txt"] == "⏹ Ronda 1: 15 puntos de diferencia"

    def test_es_la_diferencia_y_no_los_puntos(self, en_marcha):
        c = en_marcha
        for _ in range(3):
            c.punto("hong", 6)
            c.punto("chung", 4)
        assert c.marcador == (18, 12) and c.parada is None

    def test_si_el_rival_puntuo_a_la_vez_la_ronda_sigue(self, en_marcha):
        c = en_marcha
        c.punto("hong", 6)
        c.punto("hong", 6)
        c.e["segundos"] = 40
        c.punto("hong", 3)
        assert c.parada
        c.punto("chung", 1)
        assert c.parada is None and c.marcador == (15, 1)
        assert (c.e["fase"], c.e["activo"], c.e["segundos"]) == ("ronda", False, 40)
        assert c.e["log"][0]["txt"] == "▶ Ronda 1: sigue"

    def test_seguir_pese_a_la_diferencia(self, en_marcha):
        """En semifinales y finales de mayores, quince de diferencia no acaban la ronda."""
        c = en_marcha
        for _ in range(3):
            c.punto("hong", 6)
        c.hacer("seguir_ronda")
        assert (c.e["fase"], c.e["activo"]) == ("ronda", True)
        c.punto("hong", 6)
        assert c.parada is None and c.e["activo"], "ya no vuelve a pararla"
        c.falta("chung", 5)
        assert c.parada == ("faltas", "hong", "faltas"), "las faltas sí"
        # Vale para esa ronda y no para la que viene.
        c.hacer("cerrar_ronda")
        c.hacer("saltar_descanso")
        c.empieza()
        for _ in range(3):
            c.punto("hong", 6)
        assert c.parada == ("diferencia", "hong", "puntos")

    def test_el_juez_central_la_para_y_puede_seguir(self, c):
        c.hacer("acabar_ronda")
        assert c.parada is None, "no ha empezado"
        c.empieza()
        c.e["segundos"] = 77
        c.hacer("acabar_ronda")
        assert c.parada == ("central", None, "jueces")
        assert c.e["log"][0]["txt"] == "⏹ Ronda 1: la para el Juez Central"
        c.hacer("seguir_ronda")
        assert (c.parada, c.e["segundos"], c.e["activo"]) == (None, 77, True)
        assert c.e["seguirConDiferencia"] is False

    def test_anular_lo_que_la_paro_la_devuelve(self, en_marcha):
        c = en_marcha
        c.falta("hong", 5)
        c.anula(4)
        assert c.parada is None and c.e["activo"] is False and c.faltas == (4, 0)
        # Pero no si se acabó el tiempo o la paró él.
        c.se_acaba()
        c.anula(3)
        assert c.parada == ("tiempo", "chung", "puntos")

    def test_de_un_motivo_a_otro(self, en_marcha):
        c = en_marcha
        for _ in range(3):
            c.punto("chung", 6)
        c.falta("hong", 5)
        assert c.parada == ("faltas", "chung", "faltas")
        c.anula(7)
        assert c.parada == ("diferencia", "chung", "puntos")


class TestCerrar:
    def test_no_se_cierra_sin_pararla(self, en_marcha):
        en_marcha.punto("hong", 2)
        en_marcha.hacer("cerrar_ronda")
        assert en_marcha.e["rondas"] == [] and en_marcha.e["activo"]

    @por_los_dos_lados
    def test_la_gana_quien_hizo_mas_puntos(self, en_marcha, lado, rival):
        c = en_marcha
        c.punto(lado, 3)
        c.punto(rival, 2)
        c.falta(lado)
        c.punto(lado, 1)
        c.se_acaba()
        # El Juez Central no puede darla al otro: para eso corrige los puntos.
        c.hacer("cerrar_ronda", color=rival)
        (r,) = c.e["rondas"]
        assert (r["id"], r["ganador"], r["por"], r["motivo"], r["segundos"]) == (
            "r1", lado, "puntos", "tiempo", 0)
        assert r["cuentas"][lado] == {"puntos": 4, "giro": 0, "faltas": 1}
        assert r["cuentas"][rival] == {"puntos": 3, "giro": 0, "faltas": 0}
        assert c.e["ganadas"] == {lado: 1, rival: 0}
        h = c.e["historial"][-1]
        texto = "Ronda 1: 4–3" if lado == "hong" else "Ronda 1: 3–4"
        assert (h["nombre"], h["color"], h["pts"], h["esDecision"], h["esRonda"]) == (texto, lado, 0, True, True)
        assert c.e["log"][0]["txt"].endswith(f"{texto} · la gana {NOMBRE[lado]}")

    @por_los_dos_lados
    def test_empatada_la_gana_quien_hizo_mas_con_giro(self, en_marcha, lado, rival):
        c = en_marcha
        c.punto(rival, 3)
        c.punto(rival, 1)
        c.punto(lado, 4)
        c.se_acaba()
        assert c.parada == ("tiempo", lado, "giro")
        c.hacer("cerrar_ronda")
        assert c.e["historial"][-1]["nombre"] == "Ronda 1: 4–4 (por los puntos con giro)"

    @por_los_dos_lados
    def test_empatada_del_todo_la_señalan_los_jueces(self, en_marcha, lado, rival):
        c = en_marcha
        c.punto("hong", 2)
        c.punto("chung", 2)
        c.se_acaba()
        assert c.parada == ("tiempo", None, "jueces")
        for color in ({}, {"color": "verde"}):
            c.hacer("cerrar_ronda", **color)
            assert c.e["rondas"] == [], "sin decir quién, no se cierra"
        c.hacer("cerrar_ronda", color=lado)
        assert (c.e["rondas"][0]["ganador"], c.e["rondas"][0]["por"]) == (lado, "jueces")
        assert c.e["historial"][-1]["nombre"] == "Ronda 1: 2–2 (por decisión de los jueces)"

    def test_el_descanso_corre_solo_y_da_paso_a_la_siguiente(self, c):
        c.hacer("crono_reset", segundosMax=90)
        c.empieza().punto("hong", 2)
        c.se_acaba()
        c.hacer("cerrar_ronda")
        assert (c.e["fase"], c.e["ronda"], c.e["segundos"], c.e["activo"]) == ("descanso", "r2", 60, True)
        assert c.marcador == (0, 0) and c.e["empezada"] is False
        # Tocar dos veces «cerrar» no cierra la siguiente.
        c.hacer("cerrar_ronda", color="hong")
        assert len(c.e["rondas"]) == 1
        c.hacer("crono_pause")
        c.hacer("crono_start")
        assert c.e["activo"] and c.e["empezada"] is False, "el descanso se puede parar y seguir"
        c.se_acaba()
        assert (c.e["fase"], c.e["segundos"], c.e["activo"]) == ("ronda", 90, False)
        assert c.e["log"][0]["txt"] == "🔢 Ronda 2: lista para empezar"

    def test_saltar_el_descanso(self, c):
        c.hacer("saltar_descanso")
        assert c.e["log"] == [], "fuera del descanso no hace nada"
        c.empieza().se_acaba()
        c.hacer("cerrar_ronda", color="hong")
        c.hacer("saltar_descanso")
        assert (c.e["fase"], c.e["ronda"], c.e["segundos"], c.e["activo"]) == ("ronda", "r2", 120, False)


# ══════════════════════════════════════════════════════════════════
#  El combate
# ══════════════════════════════════════════════════════════════════

class TestGanador:
    @por_los_dos_lados
    def test_gana_quien_se_lleva_dos_rondas(self, c, lado, rival):
        c.ronda(lado)
        assert c.e["ganadorManualColor"] == ""
        c.ronda(lado)
        assert (c.e["ganadorManualColor"], c.e["ganadorManualMotivo"], c.e["ganadorPor"]) == (
            lado, "Por rondas (PTF)", "PTF")
        assert c.avisos == [("ganador", NOMBRE[lado], lado, "Por rondas (PTF)")]
        assert c.e["ganadorPendienteCierre"] and c.e["ganadorPendienteNombre"] == NOMBRE[lado]
        assert c.e["derrotaData"] is None and c.e["activo"] is False
        assert [h["nombre"] for h in c.e["historial"] if h.get("esDecision")] == [
            *([f"Ronda {n}: 2–0" if lado == "hong" else f"Ronda {n}: 0–2" for n in (1, 2)]),
            "Por rondas (PTF)",
        ]
        assert c.e["log"][0]["txt"] == f"🏆 {NOMBRE[lado].upper()} GANA · Por rondas (PTF)"

    @por_los_dos_lados
    def test_con_una_cada_uno_decide_la_tercera(self, c, lado, rival):
        c.ronda(lado, 6)
        c.ronda(rival, 1)
        assert (c.e["ronda"], c.ganadas, c.e["ganadorManualColor"]) == ("r3", (1, 1), "")
        # Cuentan las rondas: los puntos de las anteriores no.
        c.ronda(rival, 1)
        assert c.e["ganadorManualColor"] == rival and c.e["ganadas"] == {lado: 1, rival: 2}

    @por_los_dos_lados
    @pytest.mark.parametrize("decision, motivo, pierde", [
        ("RSC", "El árbitro detiene el combate (RSC)", False),
        ("WDR", "Retirada (WDR)", False),
        ("DSQ", "Descalificación (DSQ)", True),
        ("DQB", "Descalificación por conducta antideportiva (DQB)", True),
    ])
    def test_se_acaba_sin_esperar_a_las_rondas(self, en_marcha, lado, rival, decision, motivo, pierde):
        c = en_marcha
        c.hacer("declarar_ganador", color=lado, decision=decision)
        assert (c.e["ganadorManualColor"], c.e["ganadorManualMotivo"], c.e["ganadorPor"]) == (
            lado, motivo, decision)
        assert c.e["activo"] is False
        derrota = {"perdedor": NOMBRE[rival], "razon": motivo}
        assert c.e["derrotaData"] == (derrota if pierde else None)
        assert c.avisos == [*([("derrota", NOMBRE[rival], motivo)] if pierde else []),
                            ("ganador", NOMBRE[lado], lado, motivo)]
        h = c.e["historial"][-1]
        assert (h["nombre"], h["color"], h["esDecision"], h.get("esRonda")) == (motivo, lado, True, None)
        c.hacer("cerrar_ganador")
        assert c.e["ganadorPendienteCierre"] is False and c.e["ganadorManualColor"] == lado
        assert c.e["derrotaData"] is None

    def test_se_puede_decidir_antes_de_empezar(self, c):
        """Quien no está cuando lo llaman se da por retirado."""
        c.hacer("declarar_ganador", color="chung", decision="WDR")
        assert c.e["ganadorManualColor"] == "chung" and motor.falta_para_guardar(c.e) is None

    @pytest.mark.parametrize("datos", [
        {"color": "hong"}, {"color": "hong", "decision": "PTF"}, {"color": "hong", "decision": "KO"},
        {"color": "verde", "decision": "RSC"}, {"decision": "RSC"},
    ])
    def test_solo_las_decisiones_del_reglamento(self, en_marcha, datos):
        antes = copy.deepcopy(en_marcha.e)
        en_marcha.hacer("declarar_ganador", **datos)
        assert en_marcha.e == antes and en_marcha.avisos == []

    def test_con_el_combate_decidido_no_cambia_nada(self, en_marcha):
        c = en_marcha
        c.punto("hong", 2)
        c.hacer("declarar_ganador", color="hong", decision="RSC")
        c.avisos.clear()
        antes = copy.deepcopy(c.e)
        c.punto("chung", 3)
        c.falta("hong")
        c.anula(0)
        for accion, datos in (
            ("punto_corregido", {"color": "chung", "pts": 6}), ("crono_start", {}), ("acabar_ronda", {}),
            ("crono_reset", {"segundosMax": 60}), ("set_num_jueces", {"numJueces": 2}),
            ("nombres", {"nombreHong": "Otra"}), ("cerrar_ronda", {"color": "chung"}),
            ("declarar_ganador", {"color": "chung", "decision": "DSQ"}), ("seguir_ronda", {}),
            ("saltar_descanso", {}),
        ):
            c.hacer(accion, **datos)
            assert c.e == antes, accion
        assert c.avisos == []


class TestReabrir:
    """Deshace lo último que se cerró, por si fue sin querer."""

    def test_la_ronda_en_el_descanso(self, c):
        c.empieza().punto("hong", 2)
        c.e["segundos"] = 33
        c.hacer("acabar_ronda")
        c.hacer("cerrar_ronda")
        c.falta("chung")
        c.hacer("reabrir")
        assert c.parada == ("central", "hong", "puntos")
        assert (c.e["ronda"], c.e["segundos"], c.e["rondas"], c.ganadas) == ("r1", 33, [], (0, 0))
        assert not any(h.get("esRonda") for h in c.e["historial"])
        assert c.e["log"][0]["txt"] == "↩ Ronda 1: la reabre el Juez Central"
        # Se corrige y se vuelve a cerrar. La falta del descanso sigue en la ronda 2.
        c.hacer("punto_corregido", color="chung", pts=3)
        c.hacer("cerrar_ronda")
        assert c.e["rondas"][0]["ganador"] == "chung" and c.faltas == (0, 1)

    def test_ya_no_cuando_la_siguiente_ha_empezado(self, c):
        c.hacer("reabrir")
        assert c.e["log"] == [], "no hay nada que reabrir"
        c.ronda("hong")
        c.punto("chung", 1)  # de prueba: la segunda aún no ha empezado
        c.hacer("reabrir")
        assert c.parada == ("tiempo", "hong", "puntos") and c.e["empezada"]
        c.hacer("cerrar_ronda")
        c.hacer("saltar_descanso")
        c.empieza()
        antes = copy.deepcopy(c.e)
        c.hacer("reabrir")
        assert c.e == antes
        c.se_acaba()
        c.hacer("reabrir")
        assert c.e["ronda"] == "r2" and c.ganadas == (1, 0)

    def test_la_que_dio_el_combate(self, c):
        c.ronda("hong")
        c.ronda("hong")
        c.hacer("cerrar_ganador")
        c.hacer("reabrir")
        assert c.e["ganadorManualColor"] == "" and c.e["ganadorPor"] == ""
        assert (c.e["ronda"], c.ganadas, c.parada) == ("r2", (1, 0), ("tiempo", "hong", "puntos"))
        assert [h["nombre"] for h in c.e["historial"]] == ["PATADA AL PETO", "Ronda 1: 2–0", "PATADA AL PETO"]
        c.anula(2)
        c.hacer("cerrar_ronda", color="chung")
        assert (c.e["fase"], c.e["ronda"], c.ganadas) == ("descanso", "r3", (1, 1))

    def test_una_decision_deja_el_combate_donde_estaba(self, en_marcha):
        c = en_marcha
        c.punto("hong", 2)
        c.e["segundos"] = 50
        c.hacer("declarar_ganador", color="chung", decision="DSQ")
        c.hacer("cerrar_ganador")
        c.hacer("reabrir")
        assert (c.e["fase"], c.e["ronda"], c.e["segundos"], c.marcador) == ("ronda", "r1", 50, (2, 0))
        assert c.e["ganadorManualColor"] == "" and c.e["derrotaData"] is None and not c.e["activo"]
        assert [h["nombre"] for h in c.e["historial"]] == ["PATADA AL PETO"]
        assert c.e["log"][0]["txt"] == "↩ El Juez Central retira la decisión"
        c.empieza()
        assert c.e["activo"]

    def test_una_decision_en_el_descanso_no_reabre_la_ronda(self, c):
        c.empieza().punto("hong", 2)
        c.se_acaba()
        c.hacer("cerrar_ronda")
        c.hacer("declarar_ganador", color="hong", decision="WDR")
        c.hacer("reabrir")
        assert (c.e["fase"], c.e["ronda"], c.ganadas) == ("descanso", "r2", (1, 0))

    def test_recuerda_que_se_siguio_con_la_diferencia(self, en_marcha):
        c = en_marcha
        for _ in range(3):
            c.punto("hong", 6)
        c.hacer("seguir_ronda")
        c.hacer("acabar_ronda")
        c.hacer("cerrar_ronda")
        c.hacer("reabrir")
        c.hacer("seguir_ronda")
        assert c.parada is None and c.e["fase"] == "ronda", "la diferencia no la vuelve a parar"


# ══════════════════════════════════════════════════════════════════
#  Reloj, reset y guardar
# ══════════════════════════════════════════════════════════════════

class TestReloj:
    def test_arranca_pausa_y_cambia_de_duracion(self, c):
        c.hacer("crono_reset", segundosMax=60)
        assert (c.e["segundos"], c.e["segundosMax"]) == (60, 60)
        c.empieza()
        assert c.e["activo"] and c.e["empezada"]
        c.hacer("crono_pause")
        assert c.e["activo"] is False
        c.punto("hong", 2)
        assert c.marcador == (2, 0), "con el reloj en pausa también se puntúa"
        c.empieza()
        assert len(c.e["toques"]) == 1, "los toques de prueba se borran solo la primera vez"

    def test_la_duracion_solo_se_cambia_durante_una_ronda(self, c):
        c.empieza().se_acaba()
        c.hacer("crono_reset", segundosMax=60)
        assert c.e["segundosMax"] == 120 and c.parada
        c.hacer("cerrar_ronda", color="hong")
        c.hacer("crono_reset", segundosMax=90)
        assert (c.e["segundosMax"], c.e["segundos"], c.e["fase"]) == (120, 60, "descanso")

    def test_reset_deja_todo_a_cero_menos_duracion_y_jueces(self, c):
        c.hacer("set_num_jueces", numJueces=2)
        c.hacer("set_nombre_juez", juez="j1", nombre="Marta")
        c.hacer("crono_reset", segundosMax=90)
        c.ronda("hong")
        c.hacer("declarar_ganador", color="hong", decision="DSQ")
        c.hacer("reset")
        limpio = motor.estado_inicial("taekwondo-wt")
        limpio.update(numJueces=2, segundos=90, segundosMax=90, log=c.e["log"])
        limpio["nombresJueces"]["j1"] = "Marta"
        assert c.e == limpio and [x["txt"] for x in c.e["log"]] == ["↺ Reset"]

    @pytest.mark.parametrize("accion, datos", [
        ("especial", {"color": "hong", "pts": 2}), ("kyonggo", {"color": "hong"}),
        ("deshacer_juez", {"juez": "j1", "color": "hong"}), ("deshacer_arbitro", {"color": "hong"}),
        ("ronda", {"ronda": "r3"}), ("aprobar_oro", {}), ("rechazar_oro", {}), ("cerrar_alerta12", {}),
        ("descalificar", {"color": "hong"}), ("crono_seg", {"segundos": 5, "activo": True}),
        ("lo_que_sea", {}), (None, {}),
    ])
    def test_lo_que_es_de_hapkido_aqui_no_hace_nada(self, en_marcha, accion, datos):
        c = en_marcha
        c.punto("hong", 2)
        c.hacer("crono_pause")
        antes = copy.deepcopy(c.e)
        c.hacer(accion, **datos)
        assert c.e == antes


class TestGuardar:
    def test_sin_ganador_no_se_guarda(self, c):
        assert motor.falta_para_guardar(c.e) is None, "uno sin empezar no tiene nada que guardar"
        c.empieza()
        falta = motor.falta_para_guardar(c.e)
        assert falta.startswith("El combate todavía no tiene ganador.")
        c.punto("hong", 6)
        c.se_acaba()
        c.hacer("cerrar_ronda")
        assert motor.falta_para_guardar(c.e) == falta, "ir ganando no es ganar"
        c.hacer("saltar_descanso")
        c.ronda("hong")
        assert motor.falta_para_guardar(c.e) is None

    def test_lo_que_se_guarda(self, c):
        c.ronda("hong", 4)
        c.empieza()
        c.punto("chung", 3)
        c.punto("hong", 1)
        c.falta("hong", 2)
        c.hacer("punto_corregido", color="chung", pts=2)
        c.e["segundos"] = 18
        c.hacer("acabar_ronda")
        c.hacer("cerrar_ronda")
        c.hacer("saltar_descanso")
        c.empieza()
        c.punto("hong", 2)
        c.falta("chung")
        c.e["segundos"] = 70
        c.hacer("declarar_ganador", color="hong", decision="RSC")
        g = motor.guardar_combate_snapshot(c.e)
        assert {k: v for k, v in g.items() if k not in ("historial_completo", "jueces_detalle")} == {
            "nombre_hong": "Ana", "nombre_chung": "Luis",
            "marcador_hong": 1, "marcador_chung": 1,         # rondas ganadas
            "esq_hong": 7, "esq_chung": 3,                   # de los jueces
            "arb_hong": 1, "arb_chung": 4,                   # del central: faltas y correcciones
            "kyong_hong": 0, "kyong_chung": 0, "faltas_hong": 2, "faltas_chung": 1,
            "num_jueces": 3, "duracion_segundos": 120, "ronda_final": "r3",
            "ganador_manual": "hong", "motivo_ganador": "El árbitro detiene el combate (RSC)",
        }
        detalle = g["jueces_detalle"]
        assert detalle["sistema"] == "rondas"
        assert detalle["resultado"] == {
            "ganador_manual": "hong", "motivo": "El árbitro detiene el combate (RSC)", "por": "RSC"}
        assert [(r["id"], r["ganador"], r["por"], r["motivo"], r["segundos"],
                 r["cuentas"]["hong"]["puntos"], r["cuentas"]["chung"]["puntos"])
                for r in detalle["rondas"]] == [
            ("r1", "hong", "puntos", "tiempo", 0, 4, 0), ("r2", "chung", "puntos", "central", 18, 1, 7),
            # La que se quedó a medias también se ve, sin ganador.
            ("r3", None, None, None, 70, 3, 0),
        ]
        assert g["historial_completo"] == c.e["historial"] and detalle["log"] == c.e["log"]
        # Es una copia: lo que pase después en el tatami no la cambia.
        foto = copy.deepcopy(g)
        c.hacer("reset")
        c.e["rondas"].append("x")
        assert g == foto

    def test_la_ronda_final_es_la_ultima_que_se_disputo(self, c):
        c.ronda("hong")
        c.hacer("declarar_ganador", color="hong", decision="WDR")
        g = motor.guardar_combate_snapshot(c.e)
        assert (g["ronda_final"], len(g["jueces_detalle"]["rondas"])) == ("r1", 1)
        c.hacer("reset")
        c.hacer("declarar_ganador", color="hong", decision="WDR")
        g = motor.guardar_combate_snapshot(c.e)
        assert (g["ronda_final"], g["jueces_detalle"]["rondas"], g["marcador_hong"]) == ("r1", [], 0)

    def test_una_falta_en_el_descanso_tambien_queda(self, c):
        c.empieza().punto("hong", 2)
        c.se_acaba()
        c.hacer("cerrar_ronda")
        c.falta("chung")
        c.hacer("declarar_ganador", color="hong", decision="WDR")
        rondas = motor.guardar_combate_snapshot(c.e)["jueces_detalle"]["rondas"]
        assert [(r["id"], r["cuentas"]["hong"]["puntos"]) for r in rondas] == [("r1", 2), ("r2", 1)]

    def test_un_combate_largo_se_guarda_entero(self, en_marcha):
        c = en_marcha
        c.hacer("seguir_ronda")
        for _ in range(130):
            c.punto("hong", 1)
            c.punto("chung", 1)
        assert len(c.e["historial"]) == 260 and c.marcador == (130, 130)

    def test_los_correos_de_los_jueces_no_salen_de_la_mesa(self, c):
        """El estado llega a la pantalla del público, que no pide contraseña."""
        c.empieza()
        quien = {"juez_nombre": "Rosa", "juez_asignacion": "Juez Central", "juez_email": "rosa@prueba.test"}
        c.punto("hong", 2, ("j1", "j2", "j3"))
        c.marca("j1", "chung", 3)
        c.hacer("gamjeum", color="hong", **quien)
        c.hacer("punto_corregido", color="hong", pts=1, **quien)
        c.anula(0)
        c.se_acaba()
        c.hacer("cerrar_ronda", color="hong", **quien)
        c.hacer("declarar_ganador", color="hong", decision="DSQ", **quien)
        assert "Rosa" in json.dumps(c.e) and "@" not in json.dumps(c.e)


# ══════════════════════════════════════════════════════════════════
#  Otro reglamento por rondas
# ══════════════════════════════════════════════════════════════════

def _ronda(ident, es):
    texto = {"es": es, "en": es}
    return {"id": ident, **texto, "pantalla": texto, "boton": texto, "reporte": texto}


RONDAS_INVENTADAS = {
    "id": "rondas-inventadas",
    "arte": "inventada",
    "combate": {
        "sistema": "rondas",
        "jueces": {"minimo": 1, "maximo": 4, "defecto": 4},
        "coinciden": {"jueces": 3, "margen_ms": 400},
        "duraciones": [45],
        "duracion": 45,
        "descanso": 20,
        "gana_con": 3,
        "rondas": [_ronda(f"a{n}", f"Asalto {n}") for n in range(1, 6)],
        "puntos_esquina": [{"pts": 5, "es": "TOQUE", "en": "TOUCH"},
                           {"pts": 7, "es": "VUELTA", "en": "SPIN", "giro": True}],
        "faltas": {"gamjeum": {"nombre": "Castigo", "al_rival": 3, "al_rival_final": 8,
                               "final_segundos": 4, "maximo": 2}},
        "superioridad": 20,
        "decisiones": [{"id": "SUMA", "es": "Por asaltos", "en": "On bouts", "por_rondas": True},
                       {"id": "KO", "es": "Fuera de combate", "en": "Knockout"}],
    },
}


@pytest.fixture()
def otro(monkeypatch):
    monkeypatch.setitem(REGLAMENTOS, "rondas-inventadas", RONDAS_INVENTADAS)
    return Combate(monkeypatch, "rondas-inventadas")


def test_otro_reglamento_trae_sus_numeros(otro):
    c, tres = otro, ("j1", "j2", "j4")
    assert (c.e["numJueces"], c.e["segundos"], c.e["ronda"]) == (4, 45, "a1")
    c.empieza()
    # Aquí un punto es de tres jueces, y con menos margen.
    c.punto("hong", 5, ("j1", "j2"))
    assert c.marcador == (0, 0)
    c.punto("hong", 5, tres)
    c.punto("hong", 2, tres)
    assert c.marcador == (5, 0), "el 2 de taekwondo no existe aquí"
    for juez, ms in (("j1", 0), ("j2", 0), ("j3", 401)):
        c.ms += ms
        c.marca(juez, "hong", 5)
    assert c.marcador == (5, 0)
    c.ms += 5000

    c.e["segundos"] = 5
    c.falta("hong", final=True)
    assert c.marcador == (5, 3)
    c.e["segundos"] = 4
    c.falta("chung", final=True)
    assert c.marcador == (13, 3) and c.e["historial"][-1]["nombre"] == "Castigo #1 · Chung"
    c.punto("hong", 7, tres)
    assert c.parada is None, "diecisiete no llegan a veinte"
    c.punto("hong", 5, tres)
    assert c.parada == ("diferencia", "hong", "puntos")
    assert c.e["log"][0]["txt"] == "⏹ Asalto 1: 20 puntos de diferencia"
    c.falta("hong")
    assert c.parada == ("faltas", "chung", "faltas")
    c.hacer("cerrar_ronda")
    assert c.e["historial"][-1]["nombre"] == "Asalto 1: 25–6 (Hong llegó a 2 Castigo)"
    assert (c.e["ronda"], c.e["segundos"]) == ("a2", 20)
    c.hacer("saltar_descanso")

    # Hacen falta tres asaltos, y puede haber cinco.
    for lado in ("hong", "chung", "hong"):
        c.empieza().punto(lado, 7, tres)
        c.se_acaba()
        c.hacer("cerrar_ronda")
        c.hacer("saltar_descanso")
        assert c.e["ganadorManualColor"] == ""
    assert (c.e["ronda"], c.ganadas) == ("a5", (2, 2))
    c.empieza().punto("hong", 7, tres)
    c.se_acaba()
    c.hacer("cerrar_ronda")
    assert (c.e["ganadorManualMotivo"], c.e["ganadorPor"]) == ("Por asaltos", "SUMA")
    texto = json.dumps(motor.guardar_combate_snapshot(c.e), ensure_ascii=False)
    for suyo in ("Gam-jeom", "Ronda ", "PTF", "GIRO", "PATADA", "PUÑO"):
        assert suyo not in texto


def test_con_menos_jueces_que_los_que_pide_basta_con_los_que_hay(otro):
    c = otro
    c.hacer("set_num_jueces", numJueces=1)
    c.empieza().marca("j1", "chung", 7)
    assert c.marcador == (0, 7)
