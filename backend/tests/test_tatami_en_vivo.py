"""
El tatami en vivo: lo que pasa entre los aparatos y el servidor en un combate.

Hay un tatami con su gente conectada —Juez Central, dos jueces de esquina y la
pantalla del público— y cada prueba toca los mismos botones que tocarían ellos.
El reloj no corre solo: lo mueve la prueba, así que nada espera de verdad.

Quién puede entrar a qué papel está en `test_quien_puntua.py`, y el paso de las
llaves al marcador en `test_socket_llaves.py`. Las reglas del combate, en
`test_reglamento_hapkido.py`.
"""

import copy
import json
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

from app import create_app  # noqa: E402
from app.config import DevelopmentConfig  # noqa: E402
from app.engine.combate_engine import estado_inicial  # noqa: E402
from app.extensions import db, socketio  # noqa: E402
from app.sockets import combate_ns  # noqa: E402

DevelopmentConfig.SQLALCHEMY_DATABASE_URI = "sqlite://"


class _SeAcabaElRato(Exception):
    pass


class Tatami:
    def __init__(self, app, tatami_id, camp_id, tokens, monkeypatch):
        self.app, self.id, self.camp_id = app, tatami_id, camp_id
        self.tokens, self.mp = tokens, monkeypatch
        self.gente, self.buzon, self.relojes, self.n = {}, {}, [], 0
        monkeypatch.setattr(socketio, "start_background_task", self.relojes.append)
        for rol in tokens:
            self.conectar("jc" if rol == "arbitro" else rol, rol)
        self.conectar("publico", "pantalla")

    @property
    def ts(self):
        return combate_ns.tatami_states[str(self.id)]

    @property
    def e(self):
        return self.ts["estado"]

    def conectar(self, quien, rol, query=None):
        token = self.tokens.get(rol)
        cliente = socketio.test_client(
            self.app, namespace="/combate",
            query_string=query or f"tatami_id={self.id}&rol={rol}",
            **({"auth": {"token": token}} if token else {}),
        )
        self.gente[quien], self.buzon[quien] = cliente, []
        return cliente.is_connected("/combate")

    def visto(self, quien, mensaje):
        """Todo lo que le ha llegado a `quien` con ese nombre."""
        if self.gente[quien].is_connected("/combate"):
            self.buzon[quien] += self.gente[quien].get_received("/combate")
        return [r["args"][0] for r in self.buzon[quien] if r["name"] == mensaje]

    def manda(self, quien, mensaje, datos=None):
        self.gente[quien].emit(mensaje, *([] if datos is None else [datos]), namespace="/combate")

    def a_la_vista(self):
        """El tatami tal como se manda a los aparatos."""
        return json.loads(json.dumps(combate_ns._build_estado_broadcast(self.ts)))

    def publico_ve(self):
        return self.visto("publico", "estado")[-1]["datos"]

    def toca(self, quien, accion, ev_id=None, **datos):
        """Toca un botón. Devuelve el motivo si el servidor lo rechaza.

        Aceptado o no, el servidor confirma siempre que le llegó, y una sola
        vez: sin esa confirmación el aparato lo reenvía. Y lo que cambie lo
        tienen que ver quien lo tocó y el público.
        """
        self.n += 1
        ev_id = ev_id or f"ev{self.n}"
        antes = len(self.visto(quien, "ack")), len(self.visto(quien, "accion_rechazada"))
        como_estaba = self.a_la_vista()
        self.manda(quien, "evento", {"evId": ev_id, "evento": {"accion": accion, **datos}})
        assert self.visto(quien, "ack")[antes[0]:] == [{"evId": ev_id}], accion
        ahora = self.a_la_vista()
        if ahora != como_estaba:
            assert self.publico_ve() == ahora, accion
            assert self.visto(quien, "estado_confirmado")[-1]["datos"] == ahora, accion
        rechazos = self.visto(quien, "accion_rechazada")[antes[1]:]
        return rechazos[0]["message"] if rechazos else None

    def segundos(self, n, reloj=-1, entretanto=lambda: None):
        """Deja correr `n` segundos el reloj del servidor.

        `entretanto` es lo que alguien toca mientras el reloj duerme el primero.
        """
        quedan = [n]

        def dormir(s):
            assert s == 1
            if not quedan[0]:
                raise _SeAcabaElRato
            if quedan[0] == n:
                entretanto()
            quedan[0] -= 1

        self.mp.setattr(socketio, "sleep", dormir)
        try:
            self.relojes[reloj]()
        except _SeAcabaElRato:
            pass

    def combate(self, segundos=120, jueces=2):
        """Lo deja listo para puntuar: encendido, con nombres y jueces."""
        self.toca("jc", "activar_tatami")
        self.toca("jc", "nombres", nombreHong="Ana", nombreChung="Luis")
        self.toca("jc", "set_num_jueces", numJueces=jueces)
        self.toca("jc", "crono_reset", segundosMax=segundos)
        return self

    def punto(self, quien, color, pts=1, nombre="CUERPO"):
        return self.toca(quien, "punto_juez", juez=quien, color=color, pts=pts, nombre=nombre)

    def llave(self, *nombres, tatami_id=None, tipo="combate", nombre="Avanzados 15-17"):
        """Una llave en la cola. En figuras, el que acaba en «*» es especial."""
        from app.api.llaves import generar_estructura, generar_estructura_figuras
        from app.models.llave import Llave

        generar = generar_estructura if tipo == "combate" else generar_estructura_figuras
        llave = Llave(
            campeonato_id=self.camp_id, tatami_id=tatami_id or self.id, tipo=tipo,
            nombre=nombre, descripcion="De 15 a 17 años", estado="pendiente",
            estructura=generar([{"nombre": n.strip("*"), "especial": n.endswith("*")} for n in nombres]),
        )
        db.session.add(llave)
        db.session.commit()
        return llave


@pytest.fixture(scope="module")
def app():
    return create_app("development")


JUECES = {"j1": ("uno@prueba.test", "Marta"), "j2": ("dos@prueba.test", "Iván"),
          "j3": ("tres@prueba.test", "Sol")}


@contextmanager
def montar_tatami(app, tmp_path, monkeypatch, jueces=("j1", "j2"), **campeonato):
    monkeypatch.delenv("TATAMI_SIN_IDENTIDAD", raising=False)
    monkeypatch.setattr(combate_ns, "_SNAPSHOT_PATH", tmp_path / "tatamis.json")
    monkeypatch.setattr(combate_ns, "_snapshots_cargados", True)
    combate_ns.tatami_states.clear()

    with app.app_context():
        db.create_all()
        from flask_jwt_extended import create_access_token

        from app.models.asignacion import AsignacionJuez
        from app.models.campeonato import Campeonato
        from app.models.tatami import Tatami as TatamiModel
        from app.models.usuario import Usuario
        from app.seeds.seed_categorias import seed_categorias

        seed_categorias()
        gente = {
            "arbitro": Usuario(email="jc@prueba.test", nombre="Rosa", rol="admin", es_superadmin=True),
            **{j: Usuario(email=JUECES[j][0], nombre=JUECES[j][1], rol="juez") for j in jueces},
        }
        for u in gente.values():
            u.activo, u.password_hash = True, "-"  # aquí nadie entra con contraseña
        db.session.add_all(gente.values())
        camp = Campeonato(nombre="Copa de prueba", activo=True, **campeonato)
        db.session.add(camp)
        db.session.flush()
        tatami = TatamiModel(campeonato_id=camp.id, numero=3)
        db.session.add(tatami)
        db.session.flush()
        db.session.add_all([
            AsignacionJuez(tatami_id=tatami.id, usuario_id=gente[r].id, rol_tatami=r)
            for r in jueces
        ])
        db.session.commit()
        tokens = {
            r: create_access_token(
                identity=str(u.id), additional_claims={"nombre": u.nombre, "email": u.email})
            for r, u in gente.items()
        }
        yield Tatami(app, tatami.id, camp.id, tokens, monkeypatch)
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def t(app, tmp_path, monkeypatch):
    with montar_tatami(app, tmp_path, monkeypatch) as tatami:
        yield tatami


def _guardados():
    from app.models.combate import Combate

    db.session.rollback()  # lo que no se llegó a confirmar no está guardado
    return Combate.query.order_by(Combate.id).all()


# ══════════════════════════════════════════════════════════════════
#  De principio a fin
# ══════════════════════════════════════════════════════════════════

def test_un_combate_de_principio_a_fin(t):
    t.combate(segundos=60)
    assert t.e["log"][-1]["txt"] == "[ON] Tatami activado"
    t.toca("jc", "set_nombre_juez", juez="j1", nombre="Marta")
    t.toca("jc", "crono_start")
    t.segundos(10)
    t.punto("j1", "hong", 3, "GIRO CABEZA")
    t.punto("j2", "chung", 1)
    t.toca("jc", "especial", color="hong", pts=2, nombre="Knock Down")
    t.toca("jc", "kyonggo", color="chung")
    t.toca("jc", "gamjeum", color="hong")
    t.toca("jc", "crono_pause")
    assert t.toca("jc", "nuevo_combate") is None

    (c,) = _guardados()
    guardado = c.to_dict(include_historial=True)
    assert {k: guardado[k] for k in (
        "nombre_hong", "nombre_chung", "marcador_hong", "marcador_chung", "esq_hong", "esq_chung",
        "arb_hong", "arb_chung", "kyong_hong", "kyong_chung", "faltas_hong", "faltas_chung",
        "num_jueces", "duracion_segundos", "ronda_final", "ganador",
    )} == {
        "nombre_hong": "Ana", "nombre_chung": "Luis",
        "marcador_hong": 2.5, "marcador_chung": 0.0, "esq_hong": 1.5, "esq_chung": 0.5,
        "arb_hong": 1.0, "arb_chung": -0.5, "kyong_hong": 0, "kyong_chung": 1,
        "faltas_hong": 1, "faltas_chung": 0,
        "num_jueces": 2, "duracion_segundos": 60, "ronda_final": "r1", "ganador": "hong",
    }
    # Cada entrada dice quién la dio y en qué segundo.
    assert [(h["juez_nombre"], h["juez_asignacion"], h["juez_acceso"], h["pts"], h["tiempo"])
            for h in guardado["historial_completo"]] == [
        ("Marta", "Juez 1", "asignacion", 3, 50), ("Iván", "Juez 2", "asignacion", 1, 50),
        ("Rosa", "Juez Central", "directo", 2, 50), ("Rosa", "Juez Central", "directo", -0.5, 50),
        ("Rosa", "Juez Central", "directo", -1, 50),
    ]
    assert {r: a["nombre"] for r, a in guardado["jueces_detalle"]["asignaciones"].items()} == {
        "arbitro": "Rosa", "j1": "Marta", "j2": "Iván",
    }

    # El tatami queda a cero con la misma configuración, y ya va por el segundo.
    limpio = estado_inicial()
    limpio.update(segundos=60, segundosMax=60, numJueces=2, log=t.e["log"])
    limpio["nombresJueces"]["j1"] = "Marta"
    assert t.e == limpio and t.e["log"][0]["txt"] == "[OK] Combate guardado — Nuevo combate"
    ultimo = t.visto("publico", "estado")[-1]["datos"]
    assert (ultimo["_num_combate"], ultimo["_tatami_activo"]) == (2, True)

    t.manda("publico", "pedir_combates")
    (lista,) = t.visto("publico", "combates_actualizados")
    assert [x["nombre_hong"] for x in lista["combates"]] == ["Ana"]


def test_sin_nada_en_el_historial_no_se_guarda(t):
    t.combate()
    t.toca("jc", "nuevo_combate")
    assert _guardados() == [] and t.e["nombreHong"] == "Hong"
    t.manda("publico", "pedir_combates")
    assert t.visto("publico", "combates_actualizados") == [{"combates": []}]


@pytest.mark.parametrize("quien, ganador", [("hong", "hong"), ("chung", "chung"), (None, "empate")])
def test_gana_quien_va_por_delante(t, quien, ganador):
    t.combate()
    t.punto("j1", "hong")
    t.punto("j1", "chung")
    if quien:
        t.punto("j2", quien)
    t.toca("jc", "nuevo_combate")
    assert _guardados()[0].ganador == ganador


def test_la_decision_del_juez_central_manda_sobre_los_puntos(t):
    t.combate()
    t.punto("j1", "hong", 3)
    t.toca("jc", "declarar_ganador", color="chung", motivo="Conducta antideportiva")
    t.toca("jc", "cerrar_ganador")
    t.toca("jc", "nuevo_combate")
    (c,) = _guardados()
    assert c.ganador == "chung" and c.marcador_hong == 1.5
    assert c.jueces_detalle["resultado"]["motivo"] == "Conducta antideportiva"


def test_figuras_de_principio_a_fin(t):
    t.toca("jc", "activar_tatami")
    t.toca("jc", "cambiar_nombre_categoria", nombre="Defensa 15-17")
    t.toca("jc", "cambiar_categoria", categoria="figuras")
    assert t.e["nombre_categoria"] == "DEFENSA"
    t.toca("jc", "set_num_jueces", num_jueces=2)
    t.toca("jc", "agregar_competidor", nombre="Ana", club="Club A")
    t.toca("jc", "agregar_competidor", nombre="Sara", club="Club B", especial=True)
    for comp, notas in ((1, ("8.00", "7.50")), (2, ("9.00", "9.00"))):
        t.toca("jc", "activar_competidor", competidor_id=comp)
        for juez, nota in zip(("j1", "j2"), notas):
            t.toca(juez, "puntuar", juez_id=juez, competidor_id=comp, valor=nota)
            t.toca(juez, "confirmar_puntuacion", juez_id=juez, competidor_id=comp)
    assert t.e["log"][1]["txt"] == "[✓] Sara = 9.00 CONFIRMADO · Juez 2: Iván <dos@prueba.test>"
    t.toca("jc", "nuevo_combate")

    (c,) = _guardados()
    # El campeón es el del podio normal, aunque la especial tenga más nota. Lo
    # demás del marcador, que es de combate, va a cero.
    assert (c.nombre_hong, c.nombre_chung) == ("Ana", "DEFENSA")
    assert (c.marcador_hong, c.esq_hong, c.marcador_chung, c.esq_chung) == (15.5, 15.5, 0, 0)
    assert (c.arb_hong, c.arb_chung, c.kyong_hong, c.kyong_chung, c.faltas_hong, c.faltas_chung) == (0,) * 6
    assert (c.ronda_final, c.ganador, c.num_jueces, c.duracion_segundos) == ("figuras", "hong", 2, 0)
    assert [(r["nombre"], r["puesto"], r["total"]) for r in c.jueces_detalle["ranking"]] == [
        ("Sara", 1, 18.0), ("Ana", 1, 15.5),
    ]
    assert c.jueces_detalle["asignaciones"]["j1"]["nombre"] == "Marta"
    # Queda lista otra categoría, con el mismo nombre y sin nadie.
    assert t.e["nombre_categoria"] == "DEFENSA" and t.e["competidores"] == []
    assert t.e["log"][0]["txt"] == "[OK] DEFENSA guardada — Nueva categoría"
    # Las figuras no cuentan para el número de combate del día.
    assert combate_ns._num_combate_hoy(t.id) == 1


def test_figuras_solo_con_especiales_y_sin_nadie(t):
    t.toca("jc", "activar_tatami")
    t.toca("jc", "cambiar_categoria", categoria="figuras")
    t.toca("jc", "nuevo_combate")
    assert _guardados() == []
    t.toca("jc", "agregar_competidor", nombre="Sara", especial=True)
    t.toca("jc", "nuevo_combate")
    assert [(c.nombre_hong, c.ganador) for c in _guardados()] == [("Sara", "hong")]


def test_en_el_acta_salen_todos_los_jueces(t):
    """El asignado que no llegó a entrar, y quien ocupó de verdad cada puesto."""
    from app.models.asignacion import AsignacionJuez
    from app.models.usuario import Usuario

    ausente = Usuario(email="tres@prueba.test", nombre="Noa", rol="juez", activo=True, password_hash="-")
    db.session.add(ausente)
    db.session.flush()
    db.session.add(AsignacionJuez(tatami_id=t.id, usuario_id=ausente.id, rol_tatami="j3"))
    db.session.commit()
    t.tokens["j2"] = t.tokens["arbitro"]
    t.conectar("j2", "j2")
    t.combate()
    t.punto("j1", "hong")
    t.toca("jc", "nuevo_combate")
    jueces = _guardados()[0].jueces_detalle["asignaciones"]
    assert {r: (j["nombre"], j["email"], j["asignacion"], j["origen"]) for r, j in jueces.items()} == {
        "arbitro": ("Rosa", "jc@prueba.test", "Juez Central", "directo"),
        "j1": ("Marta", "uno@prueba.test", "Juez 1", "asignacion"),
        "j2": ("Rosa", "jc@prueba.test", "Juez 2", "directo"),
        "j3": ("Noa", "tres@prueba.test", "Juez 3", "asignacion"),
    }


# ══════════════════════════════════════════════════════════════════
#  Lo que no se puede hacer
# ══════════════════════════════════════════════════════════════════

SOLO_EL_JUEZ_CENTRAL = """
    activar_tatami desactivar_tatami cambiar_categoria cambiar_nombre_categoria
    cambiar_descripcion nuevo_combate reset reset_figuras crono_start crono_pause
    crono_reset ronda set_num_jueces especial deshacer_arbitro kyonggo gamjeum
    aprobar_oro rechazar_oro declarar_ganador descalificar cerrar_ganador
    cerrar_derrota cerrar_alerta12 anular_entrada agregar_competidor eliminar_competidor
    activar_competidor cerrar_puntuacion reevaluar_empate finalizar mostrar_arbol
    activar_combate_llave soltar_combate_llave activar_grupo_figuras
    soltar_grupo_figuras resolver_registro_local nombres set_nombre_juez crono_seg
    una_que_se_invente_manana
""".split()

# Con qué datos se toca cada botón del marcador, y quién lo toca.
DEL_MARCADOR = {
    "punto_juez": ("j1", {"juez": "j1", "color": "hong", "pts": 1, "nombre": "x"}),
    "deshacer_juez": ("j1", {"juez": "j1", "color": "hong"}),
    "especial": ("jc", {"color": "hong", "pts": 2, "nombre": "x"}),
    "deshacer_arbitro": ("jc", {"color": "hong"}),
    "kyonggo": ("jc", {"color": "hong"}),
    "gamjeum": ("jc", {"color": "hong"}),
    "crono_start": ("jc", {}),
    "ronda": ("jc", {"ronda": "r2"}),
    "set_num_jueces": ("jc", {"numJueces": 3}),
    "nombres": ("jc", {"nombreHong": "X", "nombreChung": "Z"}),
    "anular_entrada": ("jc", {"idx": 0}),
    "declarar_ganador": ("jc", {"color": "hong"}),
    "descalificar": ("jc", {"color": "hong"}),
    "aprobar_oro": ("jc", {}),
    "rechazar_oro": ("jc", {}),
}


def _no_cambian_nada(t, acciones, motivo):
    """Ninguna de esas acciones entra, y todas dan ese motivo (o ninguno)."""
    antes = copy.deepcopy(t.e)
    for accion in acciones:
        quien, datos = DEL_MARCADOR.get(accion, ("jc", {}))
        rechazo = t.toca(quien, accion, **datos)
        assert rechazo is None if motivo is None else rechazo.startswith(motivo), accion
        assert t.e == antes, accion


def test_un_juez_de_esquina_no_hace_lo_del_juez_central(t):
    t.combate()
    antes = copy.deepcopy(t.e)
    datos = {
        "color": "hong", "numJueces": 3, "nombreHong": "X", "nombreChung": "Z",
        "juez": "j2", "nombre": "Otro", "segundos": 5, "activo": True,
    }
    for accion in SOLO_EL_JUEZ_CENTRAL:
        assert t.toca("j1", accion, **datos) == "Esta acción requiere Juez Central.", accion
    assert t.e == antes and t.ts["tatami_activo"] is True


def test_el_publico_solo_mira(t):
    t.combate()
    antes = copy.deepcopy(t.e)
    for accion, (_, datos) in DEL_MARCADOR.items():
        t.toca("publico", accion, **datos)
    assert t.e == antes


def test_con_el_tatami_apagado_se_prepara_pero_no_se_puntua(t):
    t.toca("jc", "nombres", nombreHong="Ana", nombreChung="Luis")
    t.toca("jc", "set_num_jueces", numJueces=3)
    t.toca("jc", "crono_reset", segundosMax=90)
    t.toca("jc", "ronda", ronda="r2")
    assert (t.e["nombreHong"], t.e["numJueces"], t.e["segundos"], t.e["ronda"]) == ("Ana", 3, 90, "r2")
    _no_cambian_nada(t, [
        "punto_juez", "deshacer_juez", "especial", "deshacer_arbitro", "kyonggo", "gamjeum",
        "crono_start", "declarar_ganador", "descalificar", "aprobar_oro", "rechazar_oro",
        "anular_entrada", "nuevo_combate",
    ], None)
    t.toca("jc", "reset")
    assert t.e["nombreHong"] == "Hong"


def test_apagar_el_tatami_para_el_reloj(t):
    t.combate(segundos=60)
    t.toca("jc", "crono_start")
    t.segundos(20)
    t.toca("jc", "desactivar_tatami")
    assert (t.ts["tatami_activo"], t.ts["crono_activo"]) == (False, False)
    assert t.e["log"][0]["txt"] == "[OFF] Tatami desactivado"
    assert t.publico_ve()["_tatami_activo"] is False
    # Al encenderlo sigue parado donde iba, y se reanuda con un solo toque.
    t.toca("jc", "activar_tatami")
    assert (t.publico_ve()["segundos"], t.publico_ve()["activo"]) == (40, False)
    t.toca("jc", "crono_start")
    t.segundos(5)
    assert (t.e["segundos"], t.e["activo"]) == (35, True)


@pytest.mark.parametrize("nombres", [
    {}, {"nombreHong": "Ana"}, {"nombreChung": "Luis"}, {"nombreHong": "Ana", "nombreChung": "  "},
])
def test_sin_los_dos_nombres_no_se_empieza(t, nombres):
    t.toca("jc", "activar_tatami")
    t.toca("jc", "nombres", **nombres)
    _no_cambian_nada(t, [
        "punto_juez", "deshacer_juez", "especial", "deshacer_arbitro", "kyonggo", "gamjeum",
        "crono_start", "aprobar_oro", "rechazar_oro", "declarar_ganador", "descalificar",
    ], "Ingresa los nombres de ambos competidores")


def test_con_la_alerta_abierta_solo_decide_el_juez_central(t):
    t.combate()
    t.toca("jc", "crono_start")
    for _ in range(6):
        t.toca("jc", "especial", color="hong", pts=2, nombre="Knock Down")
    alerta = {"hong": "12.0", "chung": "0.0", "lider": "Hong", "diferencia": "12.0",
              "motivo": "Superioridad técnica"}
    for quien in ("jc", "j1", "j2", "publico"):
        assert t.visto(quien, "alerta12") == [alerta]
    assert t.ts["crono_activo"] is False
    _no_cambian_nada(t, [
        "punto_juez", "deshacer_juez", "especial", "deshacer_arbitro", "kyonggo", "gamjeum",
        "crono_start", "ronda", "set_num_jueces", "nombres", "anular_entrada",
    ], "Combate en pausa por la alerta de superioridad.")
    # Al reanudar, el reloj vuelve a correr sin tocar nada más.
    t.toca("jc", "cerrar_alerta12", reanudar=True)
    assert t.e["activo"] is True and t.ts["crono_activo"] is True
    t.segundos(1)
    assert t.e["segundos"] == 119


def test_cerrar_la_alerta_sin_reanudar_deja_el_reloj_parado(t):
    t.combate()
    for _ in range(6):
        t.toca("jc", "especial", color="hong", pts=2, nombre="Knock Down")
    t.toca("jc", "cerrar_alerta12")
    assert t.e["alerta12Data"] is None and t.ts["crono_activo"] is False


def test_con_ganador_el_combate_esta_cerrado(t):
    t.combate()
    t.punto("j1", "hong")
    t.toca("jc", "declarar_ganador", color="hong", motivo="Superioridad técnica")
    # Con el aviso en pantalla no entra nada, ni guardar: se cierra primero.
    _no_cambian_nada(t, [*DEL_MARCADOR, "nuevo_combate", "reset", "crono_reset"], None)
    t.toca("jc", "cerrar_ganador")
    _no_cambian_nada(t, [
        "punto_juez", "deshacer_juez", "especial", "deshacer_arbitro", "kyonggo", "gamjeum",
        "crono_start", "ronda", "declarar_ganador", "descalificar", "set_num_jueces", "nombres",
        "anular_entrada",
    ], "El combate ya tiene ganador.")
    t.toca("jc", "nuevo_combate")
    assert _guardados()[0].ganador == "hong"


def test_figuras_pide_un_nombre_de_categoria(t):
    t.toca("jc", "activar_tatami")
    t.toca("jc", "cambiar_categoria", categoria="figuras")
    t.toca("jc", "cambiar_nombre_categoria", nombre="15-17")
    motivo = "Ingresa un nombre de categoría válido usando solo letras y espacios."
    assert t.toca("jc", "agregar_competidor", nombre="Ana") == motivo
    assert t.toca("jc", "nuevo_combate") == motivo
    t.toca("jc", "cambiar_nombre_categoria", nombre="Armas")
    assert t.toca("jc", "agregar_competidor", nombre="Ana") is None
    assert len(t.e["competidores"]) == 1


def test_el_mismo_toque_dos_veces_cuenta_una(t, monkeypatch):
    t.combate()
    for _ in range(2):
        t.toca("j1", "punto_juez", ev_id="repetido", juez="j1", color="hong", pts=1, nombre="x")
    assert t.e["jueces"]["j1"]["hong"] == 1
    # La lista de lo ya visto no crece sin fin.
    monkeypatch.setattr(combate_ns, "MAX_EVENTOS_VISTOS", len(t.ts["eventos_vistos"]))
    for _ in range(5):
        t.punto("j1", "hong")
    assert len(t.ts["eventos_vistos"]) <= combate_ns.MAX_EVENTOS_VISTOS


def test_lo_que_no_es_un_toque_no_tumba_nada(t):
    t.combate()
    antes = copy.deepcopy(t.e)
    for raro in ("hola", {"evento": "hola"}, {"evento": {}}, {"evId": "z"}, 7):
        t.manda("jc", "evento", raro)
    assert t.e == antes
    # Sin identificador también vale: solo que no hay nada que confirmar.
    vistos = len(t.visto("jc", "ack"))
    t.manda("jc", "evento", {"evento": {"accion": "kyonggo", "color": "hong"}})
    assert t.e["kyongHong"] == 1 and len(t.visto("jc", "ack")) == vistos


# ══════════════════════════════════════════════════════════════════
#  Los avisos a pantalla completa
# ══════════════════════════════════════════════════════════════════

def test_la_descalificacion_la_ven_todos(t):
    t.combate()
    t.toca("jc", "crono_start")
    for _ in range(3):
        t.toca("jc", "gamjeum", color="hong")
    for quien in ("jc", "j1", "publico"):
        assert t.visto(quien, "derrota") == [{"perdedor": "Ana", "razon": "3 GamJeum"}]
        assert t.visto(quien, "ganador-flash") == [{
            "tipo": "ganador-flash", "nombre": "Luis", "color": "chung",
            "motivo": "Descalificación del oponente — 3 GamJeum",
        }]
    assert t.ts["crono_activo"] is False
    # El aviso va en el marcador: lo ve también quien llega tarde, y se quita en
    # todas partes cuando la mesa lo cierra. El del ganador sigue.
    t.conectar("tarde", "pantalla")
    for quien in ("j1", "publico", "tarde"):
        assert t.visto(quien, "estado")[-1]["datos"]["derrotaData"] == {
            "perdedor": "Ana", "razon": "3 GamJeum",
        }
    t.toca("jc", "cerrar_derrota")
    for quien in ("j1", "publico", "tarde"):
        ve = t.visto(quien, "estado")[-1]["datos"]
        assert ve["derrotaData"] is None and ve["ganadorPendienteNombre"] == "Luis"


def test_el_punto_de_oro(t):
    t.combate()
    t.toca("jc", "ronda", ronda="oro")
    t.toca("jc", "crono_start")
    t.punto("j2", "chung", 2)
    # Con el punto en espera, el reloj está parado y nadie ha ganado.
    assert t.ts["crono_activo"] is False and t.visto("publico", "ganador-flash") == []
    t.toca("jc", "crono_start")
    assert (t.ts["crono_activo"], t.publico_ve()["activo"]) == (False, False)
    t.toca("jc", "rechazar_oro")
    t.toca("jc", "crono_start")
    assert t.ts["crono_activo"] is True
    t.punto("j1", "hong", 1)
    t.toca("jc", "aprobar_oro")
    assert t.visto("publico", "ganador-flash") == [{
        "tipo": "ganador-flash", "nombre": "Ana", "color": "hong", "motivo": "Punto de Oro",
    }]


def test_los_avisos_sueltos_los_manda_quien_arbitra(t):
    falta = {"tipo": "falta-flash", "tipoFalta": "gam", "color": "hong"}
    t.manda("jc", "broadcast", falta)
    assert t.visto("publico", "falta-flash") == [], "con el tatami apagado no sale nada"
    t.toca("jc", "activar_tatami")
    t.manda("publico", "broadcast", falta)
    t.manda("j1", "broadcast", {"tipo": "ganador-flash", "nombre": "Ana", "color": "hong"})
    t.manda("jc", "broadcast", {"tipo": "otra-cosa"})
    assert t.visto("j2", "falta-flash") == t.visto("j2", "otra-cosa") == []
    assert t.visto("j2", "ganador-flash") == [], "un juez de esquina no anuncia ganadores"
    t.manda("jc", "broadcast", falta)
    t.manda("jc", "broadcast", {"tipo": "falta-flash", "data": {"color": "chung"}})
    t.manda("jc", "broadcast", {"tipo": "derrota", "data": {"perdedor": "Ana"}})
    assert t.visto("publico", "falta-flash") == [
        {"tipoFalta": "gam", "color": "hong", "tipo": "gam"}, {"color": "chung", "tipo": "adv"},
    ]
    assert t.visto("publico", "derrota") == [{"perdedor": "Ana"}]


# ══════════════════════════════════════════════════════════════════
#  El reloj
# ══════════════════════════════════════════════════════════════════

def test_el_reloj_corre_hasta_el_final(t):
    t.combate(segundos=10)
    t.toca("jc", "crono_start")
    t.toca("jc", "crono_start")
    assert len(t.relojes) == 1, "tocarlo dos veces no pone dos relojes"
    t.segundos(9)
    # Cada segundo viaja solo el segundero.
    assert t.visto("publico", "crono") == [{"segundos": s, "activo": True} for s in range(9, 0, -1)]
    assert t.e["activo"] is True
    t.segundos(1)
    assert (t.e["segundos"], t.e["activo"], t.ts["crono_activo"]) == (0, False, False)
    t.segundos(1)
    assert t.e["segundos"] == 0 and len(t.visto("publico", "crono")) == 9
    ultimo = t.visto("publico", "estado")[-1]["datos"]
    assert (ultimo["segundos"], ultimo["activo"]) == (0, False)
    assert ultimo["log"][0]["txt"] == "[TIEMPO] KuMan — Fin del tiempo"
    # A cero no se puede volver a arrancar sin ponerlo otra vez.
    t.toca("jc", "crono_start")
    t.segundos(1)
    assert t.e["activo"] is False and t.ts["crono_activo"] is False


def test_pausar_y_reanudar_enseguida_no_pone_dos_relojes(t):
    t.combate(segundos=10)
    t.toca("jc", "crono_start")

    def pausar_y_reanudar():
        t.toca("jc", "crono_pause")
        t.toca("jc", "crono_start")

    # El primer reloj aún dormía su segundo: al despertar ya lo relevaron.
    t.segundos(3, reloj=0, entretanto=pausar_y_reanudar)
    assert t.e["segundos"] == 10, "el relevado no descuenta"
    assert t.e["activo"] is True and t.ts["crono_activo"] is True, "ni para al que lo relevó"
    t.segundos(4, reloj=1)
    assert t.e["segundos"] == 6


def test_el_reloj_relevado_no_para_al_nuevo(t):
    t.combate(segundos=10)
    t.toca("jc", "crono_start")

    def reiniciar_y_empezar():
        t.toca("jc", "crono_reset", segundosMax=30)
        t.toca("jc", "crono_start")
        t.e["activo"] = False  # justo lo que hacía al viejo apagar el reloj

    t.segundos(1, reloj=0, entretanto=reiniciar_y_empezar)
    assert t.ts["crono_activo"] is True
    t.e["activo"] = True
    t.segundos(2, reloj=1)
    assert t.e["segundos"] == 28


@pytest.mark.parametrize("accion, datos", [
    ("crono_pause", {}), ("crono_reset", {"segundosMax": 60}), ("reset", {}),
    ("declarar_ganador", {"color": "hong"}), ("descalificar", {"color": "hong"}),
    ("cambiar_categoria", {"categoria": "figuras"}), ("nuevo_combate", {}),
    ("desactivar_tatami", {}),
])
def test_que_para_el_reloj(t, accion, datos):
    t.combate()
    t.toca("jc", "crono_start")
    assert t.ts["crono_activo"] is True
    t.toca("jc", accion, **datos)
    assert t.ts["crono_activo"] is False
    assert not t.publico_ve().get("activo"), "las pantallas también lo ven parado"


def test_el_reloj_se_para_si_el_combate_ya_no_corre(t):
    t.combate()
    t.toca("jc", "crono_start")
    t.toca("jc", "crono_seg", segundos=50, activo=False)
    t.segundos(3)
    assert t.e["segundos"] == 50 and t.ts["crono_activo"] is False


def test_empezar_quita_el_arbol_de_la_pantalla(t):
    t.combate()
    t.toca("jc", "reset")
    llave = t.llave("Ana", "Luis")
    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    datos = t.visto("publico", "estado")[-1]["datos"]
    assert datos["_mostrar_arbol"] is True and datos["_llave_arbol"]["llave_id"] == llave.id
    t.toca("jc", "crono_start")
    datos = t.visto("publico", "estado")[-1]["datos"]
    assert (datos["_mostrar_arbol"], datos["_hay_arbol"], datos["_llave_arbol"]) == (False, True, None)
    t.toca("jc", "mostrar_arbol")
    assert t.ts["mostrar_arbol"] is True
    t.toca("jc", "mostrar_arbol", mostrar=False)
    assert t.ts["mostrar_arbol"] is False


def test_sin_arbol_no_hay_nada_que_mostrar(t):
    t.toca("jc", "activar_tatami")
    t.toca("jc", "mostrar_arbol", mostrar=True)
    assert not t.ts.get("mostrar_arbol")


# ══════════════════════════════════════════════════════════════════
#  El registro local de un juez que se quedó sin conexión
# ══════════════════════════════════════════════════════════════════

def _entrada(pts=2, color="hong", etiqueta="+2 GIRO"):
    return {"ts": 1, "etiqueta": etiqueta, "color": color, "pts": pts}


def test_solo_se_aceptan_puntos_con_sentido(t):
    t.combate()
    t.toca("j1", "proponer_registro_local", entradas=[
        _entrada(2.0), _entrada(0.5), _entrada(10), _entrada(0), _entrada(-1), _entrada(11),
        _entrada("x"), _entrada(1, "verde"), _entrada(1, "chung", "E" * 90),
    ])
    propuesta = t.ts["propuestas_local"]["j1"]
    assert propuesta["nombre"] == "Marta"
    assert [(x["pts"], x["color"]) for x in propuesta["entradas"]] == [
        (2, "hong"), (0.5, "hong"), (10, "hong"), (1, "chung"),
    ]
    assert propuesta["entradas"][-1]["etiqueta"] == "E" * 60
    assert t.e["log"][0]["txt"] == (
        "[MESA] Juez 1 envió su registro local (4 anotación(es)) — pendiente de la mesa")
    assert t.visto("jc", "estado")[-1]["datos"]["_propuestas_local"]["j1"] == propuesta


def test_nada_util_no_deja_propuesta(t):
    t.combate()
    t.toca("j1", "proponer_registro_local", entradas=[_entrada(0)])
    t.toca("j1", "proponer_registro_local")
    t.toca("jc", "proponer_registro_local", entradas=[_entrada()])
    assert t.ts["propuestas_local"] == {}
    # Y resolver lo que no existe no hace nada.
    antes = copy.deepcopy(t.e)
    t.toca("jc", "resolver_registro_local", rol="j1", aplicar=True)
    assert t.e == antes


def test_como_mucho_cien_anotaciones(t):
    t.combate()
    t.toca("j1", "proponer_registro_local", entradas=[_entrada()] * 130)
    assert len(t.ts["propuestas_local"]["j1"]["entradas"]) == 100


def test_la_mesa_lo_suma_o_lo_descarta(t):
    t.combate()
    t.toca("j1", "proponer_registro_local", entradas=[_entrada(), _entrada(1, "chung", "")])
    t.toca("j2", "proponer_registro_local", entradas=[_entrada(3)])
    t.toca("jc", "resolver_registro_local", rol="j2", aplicar=False)
    assert t.e["jueces"]["j2"]["hong"] == 0 and list(t.ts["propuestas_local"]) == ["j1"]
    assert "descartado por la mesa" in t.e["log"][0]["txt"]
    t.toca("jc", "resolver_registro_local", rol="j1", aplicar=True)
    assert t.e["jueces"]["j1"] == {"hong": 2, "chung": 1}
    assert [(h["nombre"], h["juez_nombre"]) for h in t.e["historial"]] == [
        ("GIRO (registro local)", "Marta"), ("Registro local (registro local)", "Marta"),
    ]
    assert "APLICADO: 2 punto(s)" in t.e["log"][0]["txt"]
    assert t.visto("j1", "registro_local_resuelto") == [
        {"rol": "j2", "aplicado": False}, {"rol": "j1", "aplicado": True},
    ]


def test_solo_cuentan_los_que_entraron(t):
    # Con el combate a dos jueces, lo que anotó el tercero no suma.
    t.combate(jueces=3)
    t.ts["propuestas_local"]["j3"] = {"nombre": "Juez 3", "entradas": [_entrada()]}
    t.toca("jc", "set_num_jueces", numJueces=2)
    t.toca("jc", "resolver_registro_local", rol="j3", aplicar=True)
    assert t.e["historial"] == [] and "APLICADO: 0 punto(s)" in t.e["log"][0]["txt"]


@pytest.mark.parametrize("cierre", ["ganador", "alerta", "oro", "figuras"])
def test_no_se_suma_con_el_combate_cerrado(t, cierre):
    t.combate()
    t.toca("j1", "proponer_registro_local", entradas=[_entrada()])
    if cierre == "ganador":
        t.toca("jc", "declarar_ganador", color="hong")
        t.toca("jc", "cerrar_ganador")
    elif cierre == "alerta":
        for _ in range(6):
            t.toca("jc", "especial", color="hong", pts=2, nombre="x")
    elif cierre == "oro":
        t.toca("jc", "ronda", ronda="oro")
        t.punto("j2", "chung")
    else:
        t.toca("jc", "cambiar_categoria", categoria="figuras")
    motivo = t.toca("jc", "resolver_registro_local", rol="j1", aplicar=True)
    assert motivo.startswith("No se puede aplicar ahora") and "j1" in t.ts["propuestas_local"]
    # Descartarlo sí se puede siempre.
    assert t.toca("jc", "resolver_registro_local", rol="j1", aplicar=False) is None
    assert t.ts["propuestas_local"] == {}


# ══════════════════════════════════════════════════════════════════
#  Entrar, salir y volver
# ══════════════════════════════════════════════════════════════════

def test_al_entrar_se_ve_el_tatami_entero(t):
    datos = t.visto("publico", "estado")[0]["datos"]
    assert {k: v for k, v in datos.items() if k.startswith("_")} == {
        "_categoria": "combate", "_tatami_activo": False, "_nombre_categoria": "Figuras",
        "_tatami_numero": 3, "_campeonato_nombre": "Copa de prueba", "_campeonato_id": t.camp_id,
        "_combate_llave": None, "_grupo_figuras": None, "_mostrar_arbol": False,
        "_hay_arbol": False, "_llave_arbol": None, "_num_combate": 1, "_proximos_llave": [],
        "_roles_conectados": {"arbitro": "Rosa", "j1": "Marta", "j2": "Iván"},
        "_propuestas_local": {},
    }
    assert {k: v for k, v in datos.items() if not k.startswith("_")} == estado_inicial()
    # Queda apuntado quién entró a qué.
    from app.models.asignacion import AccesoTatami

    db.session.rollback()
    assert {(x.rol_seleccionado, x.nombre_visitante) for x in AccesoTatami.query.all()} == {
        ("arbitro", "Rosa"), ("j1", "Marta"), ("j2", "Iván"), ("pantalla", "Anónimo"),
    }


def test_no_se_entra_sin_tatami_ni_con_un_papel_que_no_existe(t):
    assert t.conectar("x", "pantalla", query="rol=pantalla") is False
    assert t.conectar("x", "j9") is False
    assert t.conectar("x", "j1", query=f"tatami_id={t.id}&rol=j2") is False


def test_el_mismo_juez_desde_otro_aparato(t, monkeypatch):
    t.combate()
    viejo, sid = t.gente["j1"], t.ts["roles_activos"]["j1"]["sid"]
    avisos, emitir = [], socketio.emit
    monkeypatch.setattr(socketio, "emit", lambda *a, **k: (avisos.append((a[0], k.get("to"))), emitir(*a, **k)))
    assert t.conectar("j1", "j1") is True
    # Al aparato de antes se le dice por qué se queda fuera.
    assert ("sesion_reemplazada", sid) in avisos
    assert viejo.is_connected("/combate") is False
    assert combate_ns.roles_ocupados_para_tatami(t.id) == {"arbitro", "j1", "j2"}
    t.punto("j1", "hong")
    assert t.e["jueces"]["j1"]["hong"] == 1


def test_al_salir_un_juez_se_enteran_los_demas(t):
    t.gente["j2"].disconnect(namespace="/combate")
    assert t.visto("jc", "estado")[-1]["datos"]["_roles_conectados"] == {
        "arbitro": "Rosa", "j1": "Marta",
    }
    assert combate_ns.roles_ocupados_para_tatami(t.id) == {"arbitro", "j1"}
    assert combate_ns.roles_ocupados_para_tatami(999) == set()
    t.conectar("j2", "j2")
    assert t.publico_ve()["_roles_conectados"]["j2"] == "Iván"


def test_pedir_el_estado(t):
    t.combate()
    antes = len(t.visto("publico", "estado"))
    t.manda("publico", "pedir")
    recibidos = t.visto("publico", "estado")
    assert len(recibidos) == antes + 1 and recibidos[-1]["datos"]["nombreHong"] == "Ana"


def test_se_reinicia_el_servidor_a_mitad_de_combate(t):
    t.combate()
    llave = t.llave("Ana", "Luis")
    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    t.toca("jc", "crono_start")
    t.segundos(15)
    t.punto("j1", "hong", 3, "GIRO CABEZA")
    t.toca("j2", "proponer_registro_local", entradas=[_entrada()])
    antes = copy.deepcopy(t.ts)
    combate_ns.tatami_states.clear()
    combate_ns._snapshots_cargados = False
    t.manda("publico", "pedir")

    # Todo sigue donde estaba, con el reloj en pausa.
    antes["estado"]["activo"] = False
    assert t.e == antes["estado"] and t.e["segundos"] == 105
    de_antes = ("categoria_activa", "nombre_categoria", "tatami_activo", "secuencia", "jueces_meta",
                "tatami_numero", "campeonato_nombre", "campeonato_id", "combate_llave",
                "grupo_figuras", "mostrar_arbol", "llave_arbol", "proximos_llave", "propuestas_local")
    assert {k: t.ts.get(k) for k in de_antes} == {k: antes.get(k) for k in de_antes}
    assert t.ts["crono_activo"] is False
    t.toca("jc", "crono_start")
    t.segundos(5)
    assert t.e["segundos"] == 100


def test_una_copia_en_disco_de_una_version_anterior(t):
    """Le faltan los campos que llegaron después, y el tatami se abre igual."""
    t.combate()
    t.punto("j1", "hong")
    combate_ns._SNAPSHOT_PATH.write_text(
        json.dumps({str(t.id): {"estado": t.e, "tatami_activo": True}}), encoding="utf-8")
    combate_ns.tatami_states.clear()
    combate_ns._snapshots_cargados = False
    t.manda("publico", "pedir")
    ve = t.publico_ve()
    assert (ve["_tatami_numero"], ve["_campeonato_nombre"], ve["_campeonato_id"]) == (
        3, "Copa de prueba", t.camp_id)
    assert (ve["_categoria"], ve["_tatami_activo"], ve["_propuestas_local"]) == ("combate", True, {})
    t.punto("j1", "hong")
    assert t.e["jueces"]["j1"]["hong"] == 2


@pytest.mark.parametrize("contenido", ["esto no es JSON", None])
def test_sin_copia_en_disco_se_empieza_de_cero(t, contenido):
    combate_ns.tatami_states.clear()
    combate_ns._snapshots_cargados = False
    if contenido:
        combate_ns._SNAPSHOT_PATH.write_text(contenido, encoding="utf-8")
    t.manda("publico", "pedir")
    assert t.e == estado_inicial()


# ══════════════════════════════════════════════════════════════════
#  Con una llave en el tatami
# ══════════════════════════════════════════════════════════════════

def test_una_llave_de_cuatro_hasta_el_tercer_puesto(t):
    from app.api.llaves import podio_llave

    t.toca("jc", "activar_tatami")
    llave = t.llave("Ana", "Luis", "Sara", "Tomás")
    for ronda, resultado, estado in (
        ("Semifinal", "{rojo} avanza — 1 combate(s) pendiente(s) en Avanzados 15-17", "activa"),
        ("Semifinal", "{rojo} avanza — 2 combate(s) pendiente(s) en Avanzados 15-17", "activa"),
        ("Final", "{rojo} avanza — 1 combate(s) pendiente(s) en Avanzados 15-17", "activa"),
        ("3er puesto", "🏆 {campeon} CAMPEÓN — Avanzados 15-17", "terminada"),
    ):
        assert t.toca("jc", "activar_combate_llave", llave_id=llave.id) is None
        assert t.ts["combate_llave"]["ronda_nombre"] == ronda
        rojo = t.e["nombreHong"]
        t.punto("j1", "hong", 2)
        assert t.toca("jc", "nuevo_combate") is None
        db.session.rollback()
        campeon = (llave.estructura["campeon"] or {}).get("nombre")
        assert t.e["log"][0]["txt"] == "[LLAVE] " + resultado.format(rojo=rojo, campeon=campeon)
        assert llave.estado == estado
    assert [p["puesto"] for p in podio_llave(llave.estructura)] == [1, 2, 3]
    assert t.toca("jc", "activar_combate_llave", llave_id=llave.id) == (
        "No quedan combates pendientes en esta llave.")
    # Cada combate quedó con el nombre de la llave y su ronda.
    assert all(c.jueces_detalle["nombre_categoria"].startswith("Avanzados 15-17 · ")
               for c in _guardados())


def test_el_tercer_puesto_antes_que_la_final(t):
    """Pasa si la mesa corrige la final: mientras, se juega el otro partido."""
    from app.api.llaves import registrar_resultado

    t.toca("jc", "activar_tatami")
    llave = t.llave("Ana", "Luis", "Sara", "Tomás")
    cuadro = copy.deepcopy(llave.estructura)
    for ronda, partido, ganador in ((0, 0, 1), (0, 1, 1), (1, 0, 1), (1, 0, None)):
        registrar_resultado(cuadro, ronda, partido, ganador)
    llave.estructura = cuadro
    db.session.commit()
    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    assert t.ts["combate_llave"]["ronda_nombre"] == "3er puesto"
    azul = t.e["nombreChung"]
    t.punto("j1", "chung")
    t.toca("jc", "nuevo_combate")
    assert t.e["log"][0]["txt"] == (
        f"[LLAVE] 🥉 {azul} 3er puesto — 1 combate(s) pendiente(s) en Avanzados 15-17")
    db.session.rollback()
    assert llave.estado == "activa" and llave.estructura["campeon"] is None


def test_solo_se_anuncian_los_tres_siguientes(t):
    t.toca("jc", "activar_tatami")
    llave = t.llave(*"ABCDEFGHIJKLMNOP")
    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    siguen = t.publico_ve()["_proximos_llave"]
    assert [(x["comp1"], x["comp2"]) for x in siguen] == [
        (p["comp1"]["nombre"], p["comp2"]["nombre"]) for p in llave.estructura["rondas"][0][1:4]]


def test_si_gana_el_azul_avanza_el_azul(t):
    t.toca("jc", "activar_tatami")
    llave = t.llave("Ana", "Luis", "Sara", "Tomás")
    primero, segundo = llave.estructura["rondas"][0]
    siguen = {"ronda_nombre": "Semifinal", "comp1": segundo["comp1"]["nombre"],
              "comp2": segundo["comp2"]["nombre"]}
    rojo, azul = primero["comp1"]["nombre"], primero["comp2"]["nombre"]

    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    assert (t.e["nombreHong"], t.e["nombreChung"]) == (rojo, azul)
    assert t.e["log"][0]["txt"] == (
        f"[LLAVE] Avanzados 15-17 · Semifinal: {rojo} (Rojo) vs {azul} (Azul)")
    assert t.publico_ve()["_proximos_llave"] == [siguen]
    t.toca("jc", "crono_start")
    t.punto("j1", "chung", 2)
    t.toca("jc", "nuevo_combate")

    (c,) = _guardados()
    assert c.ganador == "chung"
    assert c.jueces_detalle["llave"] == {
        "llave_id": llave.id, "nombre": "Avanzados 15-17", "ronda_nombre": "Semifinal"}
    assert t.e["log"][0]["txt"] == f"[LLAVE] {azul} avanza — 1 combate(s) pendiente(s) en Avanzados 15-17"
    db.session.refresh(llave)
    assert llave.estado == "activa" and llave.estructura["rondas"][0][0]["ganador"] == 2
    assert llave.estructura["rondas"][1][0]["comp1"]["nombre"] == azul
    # El público vuelve a ver el árbol, ya con el resultado, y quién sigue.
    ve = t.publico_ve()
    assert ve["_mostrar_arbol"] is True and ve["_combate_llave"] is None
    assert ve["_llave_arbol"]["estructura"] == llave.estructura
    assert ve["_proximos_llave"] == [siguen]
    # Escribir a mano los nombres de un combate suelto no quita ese árbol.
    t.toca("jc", "nombres", nombreHong="Otra", nombreChung="Persona")
    assert t.publico_ve()["_mostrar_arbol"] is True

    # En la segunda semifinal no hay a quién llamar todavía; al acabar, sí.
    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    assert t.publico_ve()["_proximos_llave"] == []
    t.punto("j1", "hong")
    t.toca("jc", "nuevo_combate")
    assert [x["ronda_nombre"] for x in t.publico_ve()["_proximos_llave"]] == ["Final", "3er puesto"]


def test_al_cargar_una_llave_el_tatami_sigue_como_estaba(t):
    t.combate(segundos=90, jueces=3)
    t.toca("jc", "set_nombre_juez", juez="j2", nombre="Iván")
    llave = t.llave("Ana", "Luis")
    # Con el reloj empezado o con puntos hay que guardar o empezar de cero.
    t.toca("jc", "crono_start")
    t.segundos(1)
    motivo = "Guarda o resetea el combate actual antes de activar uno de eliminación."
    assert t.toca("jc", "activar_combate_llave", llave_id=llave.id) == motivo
    t.toca("jc", "crono_reset")
    t.punto("j1", "hong")
    assert t.toca("jc", "activar_combate_llave", llave_id=llave.id) == motivo
    t.toca("j1", "deshacer_juez", juez="j1", color="hong")
    # Recién puesto en marcha, sin un segundo gastado, sí: y el reloj se para.
    t.toca("jc", "crono_start")
    assert t.toca("jc", "activar_combate_llave", llave_id=llave.id) is None
    assert t.ts["crono_activo"] is False
    esperado = estado_inicial()
    esperado.update(segundos=90, segundosMax=90, numJueces=3, log=t.e["log"],
                    nombreHong=t.e["nombreHong"], nombreChung=t.e["nombreChung"])
    esperado["nombresJueces"]["j2"] = "Iván"
    assert t.e == esperado and {t.e["nombreHong"], t.e["nombreChung"]} == {"Ana", "Luis"}


@pytest.mark.parametrize("accion, datos, registro", [
    ("soltar_combate_llave", {},
     "[LLAVE] Combate de eliminación liberado — marcador suelto, la llave vuelve a pendiente"),
    ("reset", {}, "[LLAVE] Combate de eliminación liberado por el reset — la llave vuelve a pendiente"),
    ("nombres", {"nombreHong": "Otra", "nombreChung": "Persona"},
     "[LLAVE] El marcador cambió de competidores — llave liberada, vuelve a pendiente"),
    ("cambiar_categoria", {"categoria": "figuras"}, None),
])
def test_como_se_suelta_una_llave(t, accion, datos, registro):
    t.toca("jc", "activar_tatami")
    llave = t.llave("Ana", "Luis", "Sara", "Tomás")
    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    db.session.refresh(llave)
    assert llave.estado == "activa"
    t.toca("jc", accion, **datos)
    db.session.refresh(llave)
    assert llave.estado == "pendiente"
    assert [x["txt"] for x in t.e["log"][:1]] == ([registro] if registro else [])
    ve = t.publico_ve()
    assert (ve["_combate_llave"], ve["_mostrar_arbol"], ve["_hay_arbol"], ve["_proximos_llave"]) == (
        None, False, False, [])
    # Otra vez, ya sin llave: no hay nada que soltar ni que apuntar.
    def apuntes():
        return sum("[LLAVE]" in x["txt"] for x in t.e["log"])

    antes = apuntes()
    t.toca("jc", accion, **datos)
    assert apuntes() <= antes


def test_en_una_llave_no_vale_el_empate(t):
    t.toca("jc", "activar_tatami")
    llave = t.llave("Ana", "Luis")
    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    t.punto("j1", "hong")
    t.punto("j2", "chung")
    assert t.toca("jc", "nuevo_combate").startswith(
        "En un combate de eliminación debe haber un ganador.")
    assert _guardados() == [] and t.ts["combate_llave"]["llave_id"] == llave.id
    assert len(t.e["historial"]) == 2


def test_un_grupo_de_figuras_de_la_cola(t):
    t.toca("jc", "activar_tatami")
    grupo = t.llave("Ana", "Luis", "Sara*", tipo="figuras", nombre="Figura con armas 2")
    otro = t.llave("Tomás", "Noa", tipo="figuras", nombre="Defensa personal")

    def estados():
        db.session.expire_all()
        return grupo.estado, otro.estado

    t.combate()
    t.toca("jc", "crono_start")
    assert t.toca("jc", "activar_grupo_figuras", llave_id=grupo.id) is None
    assert t.ts["crono_activo"] is False and estados() == ("activa", "pendiente")
    assert [(c["nombre"], c["especial"]) for c in t.e["competidores"]] == [
        ("Ana", False), ("Luis", False), ("Sara", True)]
    assert (t.e["nombre_categoria"], t.e["descripcion"]) == ("FIGURA CON ARMAS", "De 15 a 17 años")
    assert t.e["log"][0]["txt"] == "[FIGURAS] FIGURA CON ARMAS — 3 competidor(es) cargado(s)"
    ve = t.publico_ve()
    assert (ve["_categoria"], ve["_nombre_categoria"]) == ("figuras", "FIGURA CON ARMAS")
    assert ve["_grupo_figuras"] == {"llave_id": grupo.id, "nombre": "Figura con armas 2"}

    # Sin notas se puede cambiar de grupo; el que se deja no se marca como hecho.
    t.toca("jc", "reset_figuras")
    assert estados() == ("pendiente", "pendiente")
    t.toca("jc", "activar_grupo_figuras", llave_id=grupo.id)
    t.toca("jc", "soltar_grupo_figuras")
    assert estados() == ("pendiente", "pendiente")
    assert t.e["log"][0]["txt"] == "[FIGURAS] Grupo liberado — vuelve a la cola como pendiente"
    t.toca("jc", "activar_grupo_figuras", llave_id=grupo.id)
    t.toca("jc", "cambiar_categoria", categoria="figuras")
    assert estados() == ("pendiente", "pendiente")

    # Con notas sin guardar, no; y una vez guardado, ese grupo ya está hecho.
    t.toca("jc", "activar_grupo_figuras", llave_id=grupo.id)
    t.toca("jc", "activar_competidor", competidor_id=1)
    t.toca("j1", "puntuar", juez_id="j1", competidor_id=1, valor="8.00")
    assert t.toca("jc", "activar_grupo_figuras", llave_id=otro.id).startswith("Termina o guarda")
    t.toca("jc", "nuevo_combate")
    assert estados() == ("terminada", "pendiente")
    assert t.toca("jc", "activar_grupo_figuras", llave_id=grupo.id) == "Este grupo ya fue calificado."
    assert t.toca("jc", "activar_grupo_figuras", llave_id=otro.id) is None


def test_sin_puntos_no_avanza_nadie(t):
    t.toca("jc", "activar_tatami")
    llave = t.llave("Ana", "Luis")
    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    assert t.toca("jc", "nuevo_combate").startswith("No hay puntos registrados")
    assert _guardados() == [] and t.ts["combate_llave"]["llave_id"] == llave.id


def test_si_el_marcador_ya_no_es_el_de_la_llave_se_guarda_suelto(t):
    t.toca("jc", "activar_tatami")
    llave = t.llave("Ana", "Luis")
    t.toca("jc", "activar_combate_llave", llave_id=llave.id)
    t.punto("j1", "hong")
    t.e["nombreHong"] = "Otra persona"  # como lo dejaría una copia vieja en disco
    t.toca("jc", "nuevo_combate")
    (c,) = _guardados()
    assert c.nombre_hong == "Otra persona" and "llave" not in c.jueces_detalle
    assert c.jueces_detalle["log"][0]["txt"].startswith("[LLAVE] El marcador ya no corresponde a ")
    db.session.refresh(llave)
    assert llave.estado == "pendiente" and llave.estructura.get("campeon") is None


def test_que_llaves_no_se_pueden_activar(t):
    from app.models.tatami import Tatami as TatamiModel

    otro = TatamiModel(campeonato_id=t.camp_id, numero=4)
    db.session.add(otro)
    db.session.commit()
    ajena = t.llave("Ana", "Luis", tatami_id=otro.id)
    propia = t.llave("Ana", "Luis")
    t.toca("jc", "activar_tatami")
    assert t.toca("jc", "activar_combate_llave", llave_id="x") == "Llave no encontrada."
    assert t.toca("jc", "activar_combate_llave") == "Llave no encontrada."
    assert t.toca("jc", "activar_combate_llave", llave_id=ajena.id) == (
        "Esta llave está asignada a otro tatami.")
    assert t.toca("jc", "activar_grupo_figuras", llave_id="x") == "Grupo de figuras no encontrado."
    assert t.toca("jc", "activar_grupo_figuras", llave_id=propia.id) == "Esa llave no es de figuras."
    t.toca("jc", "cambiar_categoria", categoria="figuras")
    assert t.toca("jc", "activar_combate_llave", llave_id=propia.id).startswith("Cambia a la categoría")
