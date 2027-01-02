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

Lo que no todos traen:

- `figuras`: sin ella no hay modalidades puntuadas, ni se ofrecen ni se aceptan.
- `edad_del_anio`: cuenta la edad que se cumple ese año, no la de ese día.
- `pesos`: los cortes oficiales por género y edad. Una categoría usa los de la
  primera edad que la contenga entera.
- `combate.sistema`: cómo se gana. Sin ella, por puntos (`combate_engine`), con sus
  `puntos_central`. Con `"rondas"`, quien se lleva `gana_con` de ellas
  (`combate_rondas_engine`), y entonces:
  - `coinciden`: cuántos jueces marcan lo mismo para que haya punto, y en cuánto
    tiempo. El valor dice qué técnica fue, así que no se repite.
  - `giro`, en un punto: los que desempatan la ronda.
  - `faltas.gamjeum`: lo que suma al rival, lo que suma en los últimos segundos y
    con cuántas se pierde la ronda.
  - `superioridad`: la diferencia que para la ronda. `descanso`: entre una y otra.
  - `decisiones`: cómo se gana. `por_rondas`, la que pone el motor; las demás las
    declara el Juez Central, y las de `descalifica` sacan ese aviso.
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
