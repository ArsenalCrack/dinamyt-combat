"""
Los reglamentos con los que se compite: un archivo de datos por cada uno.

Aquí está lo que cambia de un reglamento a otro —jueces, tiempos, rondas,
puntos, faltas, criterios, cinturones, categorías de partida— y cómo se llama en
español y en inglés. Cómo se juega con esos datos lo sabe el motor (app/engine).

- Un campeonato se rige por un solo reglamento, y no cambia una vez empezado: una
  edición nueva es otro archivo, con otro `id`.
- El `es` de cada texto es además el nombre que queda escrito en el historial.
- Hasta cuatro jueces de esquina: son los papeles j1–j4 del tatami.
- `frontend/src/reglamentos/` lleva una copia idéntica, porque el tatami y el
  panel de contingencia funcionan sin servidor. Lo vigila test_reglamentos.py.
"""

import json
from pathlib import Path

# El de los campeonatos y los combates de antes de que hubiera más de uno.
POR_DEFECTO = "hapkido-gha"

REGLAMENTOS = {
    archivo.stem: json.loads(archivo.read_text(encoding="utf-8"))
    for archivo in Path(__file__).parent.glob("*.json")
}


def cargar(id_reglamento=None):
    """El reglamento con ese id, o el de siempre si no se dice cuál. No se modifica."""
    return REGLAMENTOS[id_reglamento or POR_DEFECTO]


def del_campeonato(campeonato):
    """El reglamento de un campeonato. Un registro suelto, sin él, usa el de siempre."""
    return cargar(campeonato.reglamento if campeonato else None)


def de_arte(arte):
    """El reglamento del que salen los cinturones de esa arte, o None si no hay."""
    return next((r for r in (cargar(), *REGLAMENTOS.values()) if r["arte"] == arte), None)


def grupos_de(reglamento):
    """Sus grupos de competencia, en el orden de los cinturones."""
    return list(dict.fromkeys(c["grupo"] for c in reglamento["cinturones"]))
