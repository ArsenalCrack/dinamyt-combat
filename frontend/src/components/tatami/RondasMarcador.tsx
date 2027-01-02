"use client";

/** Las piezas del marcador por rondas que se repiten en las tres pantallas. */

import { useI18n } from "@/lib/i18n";
import type { CombatePorRondas } from "@/reglamentos";
import type { Lado, RondasState } from "./rondas";

/** Un punto por cada ronda que hay que ganar, encendidos los que ya tiene. */
export function RondasGanadas({ ganadas, reglas, color }: {
  ganadas: number; reglas: CombatePorRondas; color: Lado;
}) {
  const { t } = useI18n();
  const texto = t("tat.r.rondasGanadas", { n: ganadas, total: reglas.gana_con });
  return (
    <div className={`rondas-ganadas ${color}`} role="img" aria-label={texto} title={texto}>
      {Array.from({ length: reglas.gana_con }, (_, i) => <span key={i} className={i < ganadas ? "si" : ""} />)}
    </div>
  );
}

/** Cómo quedó cada ronda, con el color de quien la ganó. */
export function Resultados({ state, reglas }: { state: RondasState; reglas: CombatePorRondas }) {
  const { idioma } = useI18n();
  return (
    <div className="rondas-resultados">
      {reglas.rondas.map((r) => {
        const cerrada = state.rondas.find((x) => x.id === r.id);
        return (
          <div key={r.id} className={cerrada?.ganador ?? (r.id === state.ronda ? "abierta" : "")}>
            <span>{r.boton[idioma]}</span>
            <strong>{cerrada ? `${cerrada.cuentas.hong.puntos}–${cerrada.cuentas.chung.puntos}` : "·"}</strong>
          </div>
        );
      })}
    </div>
  );
}

/** Por qué está parada la ronda, o nada. */
export function useParada(state: RondasState, reglas: CombatePorRondas): string | null {
  const { t } = useI18n();
  const { gamjeum } = reglas.faltas;
  switch (state.cierre?.motivo) {
    case "tiempo": return t("tat.r.parada.tiempo");
    case "diferencia": return t("tat.r.parada.diferencia", { n: reglas.superioridad });
    case "faltas": return `${gamjeum.maximo} ${gamjeum.nombre}`;
    case "central": return t("tat.r.parada.central");
    default: return null;
  }
}
