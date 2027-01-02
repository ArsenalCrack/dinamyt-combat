"use client";

/** El celular de un juez de esquina en un combate por rondas. */

import { useI18n } from "@/lib/i18n";
import { idsJueces, type CombatePorRondas } from "@/reglamentos";
import {
  competidoresConNombre, CronoDisplay, JuezSinSitio, PanelRegistroOffline, useLibretaDeJuez,
  type Avisar, type Enviar, type RegistroResuelto,
} from "./comun";
import { LADOS, necesarios, nombreDe, rondaDe, type Lado, type RondasState } from "./rondas";

/** Lo último que marcó este juez, y si otro lo marcó también. */
function MisToques({ state, reglas, rol, color }: {
  state: RondasState; reglas: CombatePorRondas; rol: string; color: Lado;
}) {
  const { t } = useI18n();
  const total = necesarios(state, reglas);
  const mios = state.toques
    .filter((x) => x.ronda === state.ronda && x.color === color && rol in x.jueces)
    .slice(-3)
    .reverse();
  return (
    <div className="rondas-toques">
      {mios.map((x) => {
        const n = Object.keys(x.jueces).length;
        return (
          <span key={x.id} className={x.vale ? "vale" : ""}
            title={x.vale ? t("tat.r.juez.conto") : t("tat.r.juez.faltaOtro", { n, total })}>
            +{x.pts} {x.vale ? "✓" : `· ${n}/${total}`}
          </span>
        );
      })}
    </div>
  );
}

export default function RondasJuez({
  state, reglas, rol, enviarEvento, pendingEvents, connected, onFlash, registroResuelto,
}: {
  state: RondasState; reglas: CombatePorRondas; rol: string;
  enviarEvento: Enviar; pendingEvents: number; connected: boolean;
  onFlash: Avisar; registroResuelto?: RegistroResuelto;
}) {
  const { t, idioma } = useI18n();
  const offline = useLibretaDeJuez({ rol, connected, enviarEvento, onFlash, registroResuelto });

  if (!idsJueces(state.numJueces).includes(rol)) return <JuezSinSitio rol={rol} jueces={state.numJueces} />;

  const ganado = Boolean(state.ganadorManualColor);
  const conNombres = competidoresConNombre(state);
  // Sin conexión no se bloquea nada: lo que marque va a la libreta.
  const cerrado = connected && (ganado || !conNombres || state.fase === "descanso");
  const aviso = !connected ? ""
    : ganado ? t("tat.cerradoEsperaJuez")
    : !conNombres ? t("tat.r.juez.faltanNombres")
    : state.fase === "descanso" ? t("tat.r.juez.descanso")
    : state.fase === "cierre" ? t("tat.r.juez.parada")
    : !state.empezada ? t("tat.r.juez.prueba")
    : "";

  function marcar(color: Lado, { pts, es }: CombatePorRondas["puntos_esquina"][number]) {
    if (!connected) {
      offline.agregar({ etiqueta: `+${pts} ${es}`, color, pts });
      return;
    }
    onFlash(color === "hong" ? "🔴" : "🔵", `+${pts} JEUMSU`);
    enviarEvento("punto_juez", { juez: rol, color, pts });
  }

  return (
    <div style={{ maxWidth: 520, margin: "0 auto", padding: "12px 14px", minHeight: "calc(100dvh - 48px)", display: "flex", flexDirection: "column" }}>
      <div style={{
        display: "flex", justifyContent: "space-between", alignItems: "center",
        padding: "8px 14px", background: "var(--bg-card)",
        borderRadius: "var(--radius)", border: "1px solid var(--border)",
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span className={`status-dot ${connected ? "online" : "offline"}`} />
          <span style={{ fontFamily: "var(--font-display)", fontSize: "1rem", letterSpacing: "0.06em" }}>
            {rol.toUpperCase()} · {state.fase === "descanso" && !ganado
              ? t("tat.r.descanso")
              : rondaDe(reglas, state.ronda).pantalla[idioma]}
          </span>
        </div>
        <CronoDisplay segundos={state.segundos} activo={state.activo && state.fase !== "descanso"} />
      </div>

      {/* Con su sitio aunque esté vacío: que al parar la ronda no se muevan los botones. */}
      <p className="rondas-juez-aviso" aria-live="polite">{aviso}</p>

      <PanelRegistroOffline
        modo="resumen"
        conectado={connected}
        entradas={offline.entradas}
        onDeshacer={offline.deshacer}
        onLimpiar={offline.limpiar}
        descripcion={connected ? t("tat.r.juez.reconectado") : t("tat.juez.offDesc")}
      />

      <div className="grid-2" style={{ marginBottom: 8 }}>
        {LADOS.map((color) => (
          <div key={color} className={`card card-${color}`} style={{ textAlign: "center", padding: "8px", minWidth: 0 }}>
            <div className="rondas-juez-nombre" style={{ color: `var(--${color}-light)` }}>{nombreDe(state, color)}</div>
            <div style={{ fontFamily: "var(--font-display)", fontSize: "2.2rem", lineHeight: 1.1, color: `var(--${color}-vivid)` }}>
              {state.cuentas[color].puntos}
            </div>
            <MisToques state={state} reglas={reglas} rol={rol} color={color} />
          </div>
        ))}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, flex: 1 }}>
        {reglas.puntos_esquina.map((p) => LADOS.map((color) => (
          <button
            key={`${color}${p.pts}`}
            className={`combat-btn ${color}`}
            style={{ opacity: cerrado ? 0.5 : 1 }}
            disabled={cerrado}
            onClick={() => marcar(color, p)}
          >
            <span className="pts">+{p.pts}</span>
            <span className="label">{p[idioma]}</span>
          </button>
        )))}
      </div>

      {pendingEvents > 0 && (
        <div style={{ textAlign: "center", marginTop: 8 }}>
          <span className="status-dot pending" />
          <span style={{ color: "var(--orange)", fontSize: "0.85rem" }}>{t("tat.pendientes", { n: pendingEvents })}</span>
        </div>
      )}

      <div style={{ marginTop: 10 }}>
        <PanelRegistroOffline
          modo="detalle"
          conectado={connected}
          entradas={offline.entradas}
          onDeshacer={offline.deshacer}
          onLimpiar={offline.limpiar}
          descripcion=""
        />
      </div>
    </div>
  );
}
