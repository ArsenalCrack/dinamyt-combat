"""
Las artes marciales que acepta un campeonato.

Se compite con un solo reglamento (app/reglamentos), pero puede venir gente de
otras artes. `campeonatos.artes` dice de cuáles: NULL, solo la del reglamento; una
lista; u `OPEN`, cualquiera.

A quien es del arte del reglamento el grupo le sale del cinturón. A quien viene de
otra se lo elige quien inscribe: no hay fuente que diga a qué equivale su cinturón.
"""

import re
import unicodedata

from .reglamentos import del_campeonato, grupos_de

# Las del catálogo de DINAMYT, con sus mismos ids. La que falte se escribe a mano,
# y solo en un campeonato open. La web lleva la misma lista (src/lib/artes.ts).
ARTES = ("hapkido", "taekwondo", "kickboxing", "karate", "judo")

OPEN = "open"

ARTE_MAX = 60


def id_de_arte(texto):
    """Cómo se guarda un arte: el id si es de las conocidas; si no, su nombre."""
    nombre = " ".join(str(texto or "").split())
    plano = unicodedata.normalize("NFD", nombre).encode("ascii", "ignore").decode()
    clave = re.sub(r"[\s-]", "", plano).lower()  # «Tae Kwon-Do» también es taekwondo
    return clave if clave in ARTES else nombre.upper()[:ARTE_MAX]


def nombre_arte(arte):
    """Cómo se escribe: las conocidas se llaman igual en español y en inglés."""
    return arte.capitalize() if arte in ARTES else arte


def artes_que_acepta(campeonato):
    """`OPEN`, o la lista con la del reglamento delante."""
    return campeonato.artes or [del_campeonato(campeonato)["arte"]]


def leer_artes(valor, propia):
    """(artes, error) para guardar en un campeonato cuyo reglamento es del arte `propia`."""
    if valor == OPEN:
        return OPEN, None
    if not isinstance(valor or [], list):
        return None, "Las artes que acepta el campeonato no son válidas."
    raras = [str(a) for a in valor or [] if a not in ARTES and a != propia]
    if raras:
        return None, f"No conozco estas artes: {', '.join(raras)}."
    otras = [a for a in ARTES if a in (valor or []) and a != propia]
    return ([propia, *otras] if otras else None), None


def con_que_compite(campeonato, arte, grupo, ya=None):
    """
    (arte, grupo, error) de una inscripción. Los dos son None si es del arte del
    reglamento, porque el grupo le sale del cinturón.

    `ya`: con la que está inscrito. Esa vale aunque el campeonato haya dejado de
    aceptarla.
    """
    reglamento = del_campeonato(campeonato)
    arte = id_de_arte(arte)
    if not arte or arte == reglamento["arte"]:
        return None, None, None

    acepta = artes_que_acepta(campeonato)
    if acepta != OPEN and arte not in (*acepta, ya):
        lista = ", ".join(nombre_arte(a) for a in acepta)
        return None, None, f"Este campeonato no acepta {nombre_arte(arte)}. Acepta: {lista}."

    grupos = grupos_de(reglamento)
    grupo = str(grupo or "").strip().upper()
    if grupos and grupo not in grupos:
        return None, None, (
            f"Viene de {nombre_arte(arte)}: elige en qué grupo compite ({', '.join(grupos)})."
        )
    return arte, grupo if grupos else None, None
