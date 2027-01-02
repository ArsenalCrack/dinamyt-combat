"""
Con qué motor se juega cada reglamento: lo dice él, en `combate.sistema`.

El canal en vivo habla igual con todos: `estado_inicial`, `aplicar_evento`,
`fin_del_tiempo`, `falta_para_guardar`, `guardar_combate_snapshot`,
`ACCIONES_BLOQUEADAS_TRAS_GANADOR` y `APLICA_REGISTRO_LOCAL`.
"""

from .. import reglamentos
from . import combate_engine, combate_rondas_engine

MOTORES = {
    None: combate_engine,
    "rondas": combate_rondas_engine,
}


def motor_de(reglamento=None):
    """El motor de ese reglamento (su id); sin decirlo, el del de siempre."""
    return MOTORES[reglamentos.cargar(reglamento)["combate"].get("sistema")]
