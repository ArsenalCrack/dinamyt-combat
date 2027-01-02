"""
Un campeonato con su reglamento, y gente de varias artes en él.

Se compite con un solo reglamento, el que se eligió al crearlo. A quien es de esa
arte el grupo le sale del cinturón; a quien viene de otra se lo elige quien
inscribe. Y con una sola arte, todo es como antes de que hubiera varias.
"""

import io
import re
import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest  # noqa: E402
from openpyxl import Workbook, load_workbook  # noqa: E402
from sqlalchemy import inspect, text  # noqa: E402
from test_reglamentos import INVENTADO  # noqa: E402
from test_sincronizacion import _app, _crear_admin, _importar, _token  # noqa: E402

from app.artes import ARTES, id_de_arte  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.campeonato import Campeonato  # noqa: E402
from app.models.competidor import Competidor, Inscripcion  # noqa: E402
from app.models.usuario import Usuario  # noqa: E402
from app.reglamentos import REGLAMENTOS  # noqa: E402

WEB = Path(__file__).resolve().parents[2] / "frontend" / "src"
GRUPOS = "BLANCO, PRINCIPIANTE, INTERMEDIO, AVANZADO, NEGRO"


class Casa:
    """Una instalación: su administrador, su maestro y lo que piden a la API."""

    def __init__(self, ruta):
        self.app = _app(ruta)
        self.contexto = self.app.app_context()
        self.contexto.push()
        db.create_all()
        admin = _crear_admin()
        maestro = Usuario(email="maestro@test.local", nombre="MAESTRO", rol="maestro",
                          activo=True, creado_por_id=admin.id)
        maestro.set_password("secret123")
        maestro.clubes = ["DOJANG SUR"]
        db.session.add(maestro)
        db.session.commit()
        self.tokens = {"admin": _token(admin), "maestro": _token(maestro)}

    def pide(self, metodo, ruta, cuerpo=None, quien="admin", espera=200, **mas):
        cabeceras = {"Authorization": f"Bearer {self.tokens[quien]}"}
        if cuerpo is not None:
            mas["json"] = cuerpo
        r = self.app.test_client().open(ruta, method=metodo, headers=cabeceras, **mas)
        assert r.status_code == espera, r.get_json()
        return r

    def crea(self, espera=201, **cuerpo):
        r = self.pide("POST", "/api/campeonatos", {"nombre": "Copa", **cuerpo}, espera=espera)
        return r.get_json()["campeonato" if espera == 201 else "error"]

    def inscribe(self, camp, espera=201, quien="admin", **persona):
        """A una persona nueva, con lo que se le escriba en el formulario."""
        ruta = "/api/inscripciones/campeonato/" if quien == "admin" else "/api/inscripciones/maestro/campeonato/"
        cuerpo = {"competidor": {"nombre_completo": "ANA MARIA PEREZ", **persona},
                  "modalidades": ["COMBATE"]}
        r = self.pide("POST", f"{ruta}{camp['id']}", cuerpo, quien, espera)
        return r.get_json()["inscripcion" if espera == 201 else "error"]

    def importa_excel(self, camp, *filas):
        """Sube un Excel con esos encabezados y filas, dentro del campeonato o suelto."""
        libro = Workbook()
        for fila in filas:
            libro.active.append(fila)
        archivo = BytesIO()
        libro.save(archivo)
        datos = {"file": (BytesIO(archivo.getvalue()), "lista.xlsx"), "modalidades": "COMBATE"}
        if camp:
            datos["campeonato_id"] = str(camp["id"])
        return self.pide("POST", "/api/competidores/import", data=datos,
                         content_type="multipart/form-data").get_json()

    def cierra(self):
        db.session.remove()
        self.contexto.pop()


@pytest.fixture()
def casa(tmp_path):
    casa = Casa(tmp_path / "casa.db")
    yield casa
    casa.cierra()


def _con_que(ins):
    return ins["arte"], ins["cinturon"], ins["grupo_cinturon_efectivo"]


# ══════════════════════════════════════════════════════════════════
#  Crear el campeonato
# ══════════════════════════════════════════════════════════════════

def test_sin_elegir_nada_es_como_siempre(casa):
    camp = casa.crea()
    assert (camp["reglamento"], camp["artes"]) == ("hapkido-gha", ["hapkido"])
    assert casa.pide("GET", f"/api/campeonatos/{camp['id']}/config-categorias").get_json()["guardada"] is False


@pytest.mark.parametrize("pedidas, quedan", [
    ([], ["hapkido"]),
    (["hapkido"], ["hapkido"]),
    # La del reglamento está siempre, y va delante.
    (["karate", "taekwondo"], ["hapkido", "taekwondo", "karate"]),
    ("open", "open"),
])
def test_las_artes_que_acepta(casa, pedidas, quedan):
    assert casa.crea(artes=pedidas)["artes"] == quedan


@pytest.mark.parametrize("cuerpo, error", [
    ({"reglamento": "no-existe"}, "Ese reglamento no está en esta instalación."),
    ({"artes": ["taekwondo", "esgrima"]}, "No conozco estas artes: esgrima."),
    ({"artes": "todas"}, "Las artes que acepta el campeonato no son válidas."),
    ({"modalidades": []}, "Elige al menos una modalidad de estas: COMBATE, "
                          "FIGURA A MANOS LIBRES, FIGURA CON ARMAS, DEFENSA PERSONAL."),
    ({"modalidades": ["ESGRIMA"]}, "Elige al menos una modalidad de estas: COMBATE, "
                                   "FIGURA A MANOS LIBRES, FIGURA CON ARMAS, DEFENSA PERSONAL."),
])
def test_lo_que_no_existe_no_se_crea(casa, cuerpo, error):
    assert casa.crea(espera=400, **cuerpo) == error
    assert Campeonato.query.count() == 0


def test_solo_se_disputan_las_modalidades_elegidas(casa):
    camp = casa.crea(modalidades=["DEFENSA PERSONAL", "COMBATE"])
    config = casa.pide("GET", f"/api/campeonatos/{camp['id']}/config-categorias").get_json()
    assert config["guardada"] is True
    # Las demás siguen ahí, apagadas, para encenderlas después.
    assert {m["nombre"]: m["activa"] for m in config["config"]["modalidades"]} == {
        "COMBATE": True, "FIGURA A MANOS LIBRES": False,
        "FIGURA CON ARMAS": False, "DEFENSA PERSONAL": True,
    }
    [suyo] = casa.pide("GET", "/api/inscripciones/maestro/campeonatos", quien="maestro").get_json()
    assert suyo["modalidades"] == ["COMBATE", "DEFENSA PERSONAL"]
    assert (suyo["reglamento"], suyo["artes"]) == ("hapkido-gha", ["hapkido"])


def test_elegirlas_todas_es_no_haber_configurado_nada(casa):
    todas = [m["nombre"] for m in REGLAMENTOS["hapkido-gha"]["modalidades"]]
    casa.crea(modalidades=todas[::-1])
    assert Campeonato.query.one().config_categorias is None


def test_el_reglamento_no_cambia_y_las_artes_si(casa, monkeypatch):
    monkeypatch.setitem(REGLAMENTOS, "inventado", INVENTADO)
    camp = casa.crea(artes=["taekwondo"])
    ruta = f"/api/campeonatos/{camp['id']}"
    casa.inscribe(camp, arte="taekwondo", cinturon="Azul", grupo_cinturon="INTERMEDIO")

    r = casa.pide("PUT", ruta, {"nombre": "Otra", "reglamento": "inventado"}, espera=409)
    assert r.get_json()["error"] == "El reglamento no se cambia después de crear el campeonato."
    assert casa.pide("PUT", ruta, {"reglamento": "hapkido-gha", "artes": []}).get_json()["artes"] == ["hapkido"]
    # Quien ya estaba inscrito se queda, y se le puede seguir corrigiendo el grupo.
    [ins] = casa.pide("GET", f"/api/inscripciones/campeonato/{camp['id']}").get_json()
    r = casa.pide("PUT", f"/api/inscripciones/{ins['id']}",
                  {"arte": "taekwondo", "grupo_cinturon": "AVANZADO"})
    assert _con_que(r.get_json()["inscripcion"]) == ("taekwondo", "Azul", "AVANZADO")
    # Nadie más de esa arte.
    assert casa.inscribe(camp, 400, arte="taekwondo", grupo_cinturon="NEGRO") == (
        "Este campeonato no acepta Taekwondo. Acepta: Hapkido.")


# ══════════════════════════════════════════════════════════════════
#  Inscribir
# ══════════════════════════════════════════════════════════════════

def test_con_una_sola_arte_el_grupo_sale_del_cinturon(casa):
    camp = casa.crea()
    assert _con_que(casa.inscribe(camp, cinturon="azul")) == (None, "Azul", "INTERMEDIO")
    # Decir que es de hapkido es lo mismo, y el grupo no se escribe a mano.
    ins = casa.inscribe(camp, arte="Hapkido", cinturon="Negro", grupo_cinturon="BLANCO")
    assert _con_que(ins) == (None, "Negro", "NEGRO")
    assert casa.inscribe(camp, 400, cinturon="Fucsia").startswith("Cinturón 'Fucsia' no reconocido. Válidos: Blanco, ")


def test_a_quien_viene_de_otra_arte_se_le_elige_el_grupo(casa):
    camp = casa.crea(artes=["judo", "karate"])
    sin_grupo = casa.inscribe(camp, 400, arte="Judo", cinturon="Azul punta roja")
    assert sin_grupo == f"Viene de Judo: elige en qué grupo compite ({GRUPOS})."
    assert casa.inscribe(camp, 400, arte="taekwondo", grupo_cinturon="NEGRO") == (
        "Este campeonato no acepta Taekwondo. Acepta: Hapkido, Karate, Judo.")
    assert Competidor.query.count() == 0

    # Sin lista de esa arte con la que comparar, su cinturón se escribe como se llame en ella.
    ins = casa.inscribe(camp, arte="JUDÓ", cinturon=" azul  punta roja", grupo_cinturon="avanzado")
    assert _con_que(ins) == ("judo", "Azul punta roja", "AVANZADO")
    # Y no cuenta como cinturón de hapkido.
    ficha = ins["competidor"]
    assert (ficha["cinturon"], ficha["grupo_cinturon"]) == (None, None)
    assert ficha["otros_cinturones"] == {"judo": "Azul punta roja"}
    # El cinturón se puede dejar en blanco; hay artes que no usan.
    assert _con_que(casa.inscribe(camp, arte="karate", grupo_cinturon="NEGRO")) == ("karate", None, "NEGRO")
    assert casa.inscribe(camp, 400, arte="karate", cinturon="a" * 51, grupo_cinturon="NEGRO") == (
        "El cinturón no puede superar 50 caracteres.")


def test_un_campeonato_de_taekwondo(casa):
    """Con su lista de cinturones, sus grupos, la edad del año y los pesos oficiales."""
    camp = casa.crea(reglamento="taekwondo-wt", artes=["hapkido"], fecha_inicio="2026-03-01")
    assert camp["artes"] == ["taekwondo", "hapkido"]
    ellas = {"genero": "F", "peso": 50.5}
    ins = casa.inscribe(camp, cinturon="azul rojo", fecha_nacimiento="2011-12-20",
                        nombre_completo="ANA PEREZ", **ellas)
    assert _con_que(ins) == (None, "Azul/Rojo", "AZUL")
    assert (ins["competidor"]["cinturon"], ins["competidor"]["otros_cinturones"]) == (
        None, {"taekwondo": "Azul/Rojo"})
    assert casa.inscribe(camp, 400, cinturon="Marrón").startswith("Cinturón 'Marrón' no reconocido. Válidos: ")
    # Quien viene de hapkido, con su cinturón de hapkido y en el grupo que le elijan.
    assert casa.inscribe(camp, 400, arte="hapkido", cinturon="Marrón") == (
        "Viene de Hapkido: elige en qué grupo compite (BLANCO, AMARILLO, VERDE, AZUL, ROJO, NEGRO).")
    ins = casa.inscribe(camp, arte="hapkido", cinturon="Marrón", grupo_cinturon="ROJO",
                        fecha_nacimiento="2009-02-01", nombre_completo="SARA GOMEZ", **ellas)
    assert _con_que(ins) == ("hapkido", "Marrón", "ROJO")
    casa.inscribe(camp, cinturon="Rojo", fecha_nacimiento="2009-02-01", genero="F",
                  nombre_completo="EVA RUIZ")

    ruta = f"/api/campeonatos/{camp['id']}"
    vista = casa.pide("GET", f"{ruta}/secciones-preview").get_json()
    [juntas] = [s for s in vista["secciones"] if s["competidores"]]
    assert juntas["nombre"] == "COMBATE · Femenino · Color · 15-17 años · -52 kg"
    # A una le faltan meses para los quince: cuenta el año en que nació.
    assert [(c["nombre"], c["edad"]) for c in juntas["competidores"]] == [
        ("ANA PEREZ", 15), ("SARA GOMEZ", 17)]
    assert vista["avisos"] == ["EVA RUIZ: sin sección para COMBATE (faltan datos: peso)."]
    hecho = casa.pide("POST", f"{ruta}/generar-llaves", {}, espera=201).get_json()
    assert [c["competidores"] for c in hecho["creadas"]] == [2]


def test_en_uno_open_cabe_cualquier_arte(casa):
    camp = casa.crea(artes="open")
    ins = casa.inscribe(camp, arte="Tang Soo Do", cinturon="Medianoche", grupo_cinturon="NEGRO")
    assert _con_que(ins) == ("TANG SOO DO", "Medianoche", "NEGRO")
    assert _con_que(casa.inscribe(camp, cinturon="Verde")) == (None, "Verde", "INTERMEDIO")


@pytest.mark.parametrize("escrito, guardado", [
    ("taekwondo", "taekwondo"), ("TAE KWON DO", "taekwondo"), ("Kárate", "karate"),
    ("kick-boxing", "kickboxing"), ("  tang  soo do ", "TANG SOO DO"), ("", ""), (None, ""),
])
def test_un_arte_se_guarda_siempre_igual(escrito, guardado):
    assert id_de_arte(escrito) == guardado


def test_la_web_conoce_las_mismas_artes():
    lista = re.search(r"ARTES = \[(.*?)\]", (WEB / "lib" / "artes.ts").read_text(encoding="utf-8"))
    assert tuple(re.findall(r'"(\w+)"', lista.group(1))) == ARTES


def test_quien_ya_tiene_ficha_lleva_un_cinturon_por_arte(casa):
    camp = casa.crea(artes=["taekwondo"])
    ficha = casa.pide("POST", "/api/competidores", {
        "nombre_completo": "LUIS TORRES", "cinturon": "Rojo",
    }, espera=201).get_json()["competidor"]
    ins = casa.pide("POST", f"/api/inscripciones/campeonato/{camp['id']}", {
        "competidor_id": ficha["id"], "arte": "taekwondo", "cinturon": "Verde",
        "grupo_cinturon": "INTERMEDIO", "modalidades": ["COMBATE"],
    }, espera=201).get_json()["inscripcion"]
    assert _con_que(ins) == ("taekwondo", "Verde", "INTERMEDIO")
    assert (ins["competidor"]["cinturon"], ins["competidor"]["grupo_cinturon"]) == ("Rojo", "AVANZADO")

    # Se había inscrito con el arte que no era: al corregirlo, su cinturón de hapkido manda.
    r = casa.pide("PUT", f"/api/inscripciones/{ins['id']}", {"arte": ""})
    assert _con_que(r.get_json()["inscripcion"]) == (None, "Rojo", "AVANZADO")
    # Sin decir el arte, un grupo suelto no cambia nada.
    r = casa.pide("PUT", f"/api/inscripciones/{ins['id']}", {"grupo_cinturon": "BLANCO", "peso": 60})
    assert _con_que(r.get_json()["inscripcion"]) == (None, "Rojo", "AVANZADO")


def test_compite_en_la_categoria_del_grupo_que_le_eligieron(casa):
    camp = casa.crea(artes="open", modalidades=["COMBATE"], fecha_inicio="2027-03-01")
    comunes = {"fecha_nacimiento": "2000-01-01", "genero": "M"}
    casa.inscribe(camp, cinturon="Negro", **comunes)
    casa.inscribe(camp, arte="judo", cinturon="Marrón", grupo_cinturon="NEGRO", **comunes)
    casa.inscribe(camp, arte="karate", cinturon="Negro", grupo_cinturon="AVANZADO", **comunes)
    r = casa.pide("GET", f"/api/campeonatos/{camp['id']}/secciones-preview").get_json()
    assert r["avisos"] == []
    assert {s["cinturon"]: len(s["competidores"]) for s in r["secciones"] if s["competidores"]} == {
        "Negros": 2, "Avanzados": 1,
    }


# ══════════════════════════════════════════════════════════════════
#  El maestro
# ══════════════════════════════════════════════════════════════════

def test_el_maestro_envia_se_le_rechaza_y_corrige(casa):
    camp = casa.crea(artes=["karate"])
    assert casa.inscribe(camp, 400, "maestro", arte="karate").startswith("Viene de Karate: elige")
    ins = casa.inscribe(camp, 201, "maestro", arte="karate", cinturon="Café", grupo_cinturon="AVANZADO")
    assert _con_que(ins) == ("karate", "Café", "AVANZADO")

    # Quien organiza puede corregir el grupo antes de decidir.
    ruta = f"/api/inscripciones/{ins['id']}"
    r = casa.pide("PUT", ruta, {"arte": "karate", "grupo_cinturon": "INTERMEDIO"})
    assert (_con_que(r.get_json()["inscripcion"]), r.get_json()["inscripcion"]["estado"]) == (
        ("karate", "Café", "INTERMEDIO"), "pendiente")

    casa.pide("PATCH", f"{ruta}/estado", {"estado": "rechazada"})
    r = casa.pide("PUT", f"/api/inscripciones/maestro/{ins['id']}", {
        "competidor": {"nombre_completo": "ANA MARIA PEREZ", "cinturon": "Verde"},
    }, "maestro")
    assert _con_que(r.get_json()["inscripcion"]) == (None, "Verde", "INTERMEDIO")
    # El de karate sigue en su ficha para la próxima vez.
    assert r.get_json()["inscripcion"]["competidor"]["otros_cinturones"] == {"karate": "Café"}


# ══════════════════════════════════════════════════════════════════
#  Excel
# ══════════════════════════════════════════════════════════════════

def test_el_excel_de_siempre_se_importa_igual(casa):
    camp = casa.crea()
    r = casa.importa_excel(camp, ["Nombre completo", "Documento", "Cinturón", "Grupo", "Modalidades"],
                           ["Ana María Pérez", 100, "Azul", "NEGRO", "COMBATE, DEFENSA PERSONAL"],
                           ["Luis Torres Gil", 200, None, None, None],
                           ["Marta Gil Ruiz", 300, "Fucsia", None, None])
    assert (r["creados"], r["inscritos"], [e["fila"] for e in r["errores"]]) == (2, 2, [4])
    ana, luis = Inscripcion.query.order_by(Inscripcion.id).all()
    assert (ana.arte, ana.grupo_cinturon, ana.modalidades) == (None, "INTERMEDIO", ["COMBATE", "DEFENSA PERSONAL"])
    assert (luis.arte, luis.grupo_cinturon, luis.modalidades) == (None, None, ["COMBATE"])


def test_en_el_excel_cada_fila_dice_su_arte(casa):
    camp = casa.crea(artes=["taekwondo"])
    r = casa.importa_excel(camp, ["Nombre completo", "Cinturón", "Arte", "Grupo"],
                           ["Ana María Pérez", "Azul", None, None],
                           ["Luis Torres Gil", "Azul", "Taekwondo", "Avanzado"],
                           ["Marta Gil Ruiz", "Azul", "Taekwondo", None],
                           ["Pedro Ruiz Paz", "Azul", "Judo", "NEGRO"])
    assert (r["creados"], r["inscritos"]) == (2, 2)
    assert r["errores"] == [
        {"fila": 4, "error": f"Viene de Taekwondo: elige en qué grupo compite ({GRUPOS})."},
        {"fila": 5, "error": "Este campeonato no acepta Judo. Acepta: Hapkido, Taekwondo."},
    ]
    ana, luis = Inscripcion.query.order_by(Inscripcion.id).all()
    assert (ana.arte, ana.cinturon, ana.grupo_cinturon) == (None, "Azul", "INTERMEDIO")
    assert (luis.arte, luis.cinturon, luis.grupo_cinturon) == ("taekwondo", "Azul", "AVANZADO")


def test_una_lista_sin_campeonato_guarda_cada_cinturon_en_su_arte(casa):
    casa.importa_excel(None, ["Nombre completo", "Cinturón", "Arte"],
                       ["Ana María Pérez", "Azul", None], ["Luis Torres Gil", "Azul", "Taekwondo"])
    ana, luis = Competidor.query.order_by(Competidor.id).all()
    assert (ana.cinturon, ana.grupo_cinturon, ana.otros_cinturones) == ("Azul", "INTERMEDIO", None)
    assert (luis.cinturon, luis.grupo_cinturon, luis.otros_cinturones) == (None, None, {"taekwondo": "Azul"})


def _plantilla(casa, camp=None, lang="es"):
    ruta = f"/api/competidores/plantilla?lang={lang}" + (f"&campeonato_id={camp['id']}" if camp else "")
    libro = load_workbook(io.BytesIO(casa.pide("GET", ruta).data))
    hoja, notas = libro.worksheets
    listas = {str(dv.sqref): dv.formula1 for dv in hoja.data_validations.dataValidation}
    return [c.value for c in hoja[1]], [c.value for c in hoja[2]], listas, [c.value for c in notas["A"]]


def test_la_plantilla_solo_pide_el_arte_si_hay_varias(casa):
    suelta = _plantilla(casa)
    assert suelta[0] == ["Nombre completo", "Documento", "Fecha nacimiento", "Género", "Cinturón",
                         "Peso", "Club", "Especial", "Modalidades"]
    assert suelta[1][4] == "Azul" and suelta[1][8] == "COMBATE, FIGURA A MANOS LIBRES"
    assert _plantilla(casa, casa.crea()) == suelta

    cabecera, ejemplo, listas, notas = _plantilla(casa, casa.crea(artes=["karate"]))
    assert cabecera == [*suelta[0], "Arte", "Grupo"] and ejemplo[:9] == suelta[1]
    assert listas == {**suelta[2], "J2:J500": '"Karate"', "K2:K500": f'"{GRUPOS.replace(", ", ",")}"'}
    assert [n for n in notas if n not in suelta[3]] == [
        "· Arte: solo para quien no es de Hapkido — Karate. Su cinturón se escribe como se llame en su arte.",
        f"· Grupo: obligatorio para quien viene de otra arte — {GRUPOS}. A los demás les sale del cinturón.",
    ]
    en_open = _plantilla(casa, casa.crea(artes="open"), "en")
    assert en_open[0][-2:] == ["Art", "Group"]
    assert "Taekwondo, Kickboxing, Karate, Judo or another" in " ".join(filter(None, en_open[3]))


def test_la_plantilla_recien_bajada_se_puede_importar(casa, monkeypatch):
    monkeypatch.setitem(REGLAMENTOS, "inventado", INVENTADO)
    for cuerpo in ({}, {"artes": "open"}, {"reglamento": "inventado", "artes": "open"}):
        camp = casa.crea(**cuerpo)
        for lang in ("es", "en"):
            cabecera, ejemplo, _, _ = _plantilla(casa, camp, lang)
            r = casa.importa_excel(camp, cabecera, ejemplo)
            assert r["errores"] == []
        posibles = {m["nombre"] for m in REGLAMENTOS[camp["reglamento"]]["modalidades"]}
        assert set(Inscripcion.query.filter_by(campeonato_id=camp["id"]).one().modalidades) <= posibles


def test_la_plantilla_de_un_campeonato_ajeno_no_se_enseña(casa):
    camp = casa.crea()
    casa.pide("GET", f"/api/competidores/plantilla?campeonato_id={camp['id']}", quien="maestro", espera=404)
    casa.pide("GET", "/api/competidores/plantilla?campeonato_id=999", espera=404)


# ══════════════════════════════════════════════════════════════════
#  Con otro reglamento
# ══════════════════════════════════════════════════════════════════

def test_cada_campeonato_usa_los_cinturones_de_su_reglamento(casa, monkeypatch):
    monkeypatch.setitem(REGLAMENTOS, "inventado", INVENTADO)
    camp = casa.crea(reglamento="inventado", artes=["hapkido"], modalidades=["PELEA"])
    assert (camp["reglamento"], camp["artes"]) == ("inventado", ["inventada", "hapkido"])

    suyo = casa.inscribe(camp, cinturon="plateado")
    assert _con_que(suyo) == (None, "Plateado", "VIEJOS")
    assert suyo["competidor"]["otros_cinturones"] == {"inventada": "Plateado"}
    assert "Válidos: Morado, Plateado." in casa.inscribe(camp, 400, cinturon="Azul")

    # El de hapkido trae uno de su lista, y el grupo se le elige entre los de aquí.
    de_hapkido = casa.inscribe(camp, arte="hapkido", cinturon="azul", grupo_cinturon="nuevos")
    assert _con_que(de_hapkido) == ("hapkido", "Azul", "NUEVOS")
    assert de_hapkido["competidor"]["cinturon"] == "Azul"
    assert "Válidos: Blanco, " in casa.inscribe(camp, 400, arte="hapkido", cinturon="Morado", grupo_cinturon="NUEVOS")
    assert casa.inscribe(camp, 400, arte="hapkido", grupo_cinturon="INTERMEDIO") == (
        "Viene de Hapkido: elige en qué grupo compite (NUEVOS, VIEJOS).")

    # Sin foto en la inscripción, el grupo sigue saliendo de su cinturón de ahora.
    ins = db.session.get(Inscripcion, suyo["id"])
    ins.grupo_cinturon = None
    assert ins.grupo_cinturon_efectivo == "VIEJOS"


# ══════════════════════════════════════════════════════════════════
#  Llevarlo al PC del evento, y las bases de antes
# ══════════════════════════════════════════════════════════════════

@pytest.fixture()
def paquete(tmp_path):
    """Uno open con gente de dos artes, exportado desde internet."""
    casa = Casa(tmp_path / "origen.db")
    camp = casa.crea(artes="open", modalidades=["COMBATE"])
    casa.inscribe(camp, cinturon="Azul", documento="1")
    casa.inscribe(camp, arte="karate", cinturon="Café", grupo_cinturon="NEGRO", documento="2")
    paquete = casa.pide("GET", f"/api/sincronizacion/campeonato/{camp['id']}/exportar").get_json()
    casa.cierra()
    return paquete


def _lo_que_llego():
    camp = Campeonato.query.one().to_dict()
    return camp["reglamento"], camp["artes"], [
        (i.arte, i.cinturon, i.grupo_cinturon_efectivo)
        for i in Inscripcion.query.order_by(Inscripcion.id)
    ]


def test_el_reglamento_y_las_artes_viajan_al_pc_del_evento(casa, paquete):
    assert paquete["version"] == 9
    for _ in range(2):  # traerlo otra vez no cambia nada
        r = _importar(casa.app, casa.tokens["admin"], paquete)
        assert r.status_code == 200, r.get_json()
        assert _lo_que_llego() == ("hapkido-gha", "open", [
            (None, "Azul", "INTERMEDIO"), ("karate", "Café", "NEGRO"),
        ])


def test_un_paquete_de_antes_es_de_hapkido(casa, paquete):
    del paquete["campeonato"]["reglamento"], paquete["campeonato"]["artes"]
    for cosa in paquete["inscripciones"]:
        del cosa["arte"]
    for cosa in paquete["competidores"]:
        del cosa["otros_cinturones"]
    _importar(casa.app, casa.tokens["admin"], paquete)
    assert _lo_que_llego() == ("hapkido-gha", ["hapkido"], [
        (None, "Azul", "INTERMEDIO"), (None, None, "NEGRO"),
    ])


@pytest.mark.parametrize("campo, valor", [("reglamento", "wt-2030"), ("artes", ["hapkido", "esgrima"])])
def test_lo_que_aqui_no_se_conoce_no_se_importa(casa, paquete, campo, valor):
    paquete["campeonato"][campo] = valor
    r = _importar(casa.app, casa.tokens["admin"], paquete)
    assert r.status_code == 400
    assert r.get_json()["error"] == (
        "El campeonato 'COPA' usa un reglamento o unas artes que esta instalación todavía no "
        "conoce. Actualízala y vuelve a importar el paquete.")
    assert Campeonato.query.count() == 0


def test_una_base_de_antes_sigue_siendo_de_hapkido(casa):
    from app.schema_compat import ensure_optional_columns

    camp = casa.crea()
    casa.inscribe(camp, cinturon="Verde/Azul")
    nuevas = [("campeonatos", "reglamento"), ("campeonatos", "artes"),
              ("competidores", "otros_cinturones"), ("inscripciones", "arte")]
    db.session.remove()
    for tabla, columna in nuevas:
        db.session.execute(text(f"ALTER TABLE {tabla} DROP COLUMN {columna}"))
    db.session.commit()

    for _ in range(2):  # dos arranques seguidos
        ensure_optional_columns()
    for tabla, columna in nuevas:
        assert columna in {c["name"] for c in inspect(db.engine).get_columns(tabla)}
    assert _lo_que_llego() == ("hapkido-gha", ["hapkido"], [(None, "Verde/Azul", "INTERMEDIO")])
