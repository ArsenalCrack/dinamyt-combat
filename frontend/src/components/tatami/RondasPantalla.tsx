"use client";

/** La pantalla pública de un combate por rondas. */

import { useEffect, useRef } from "react";
import { formatTime } from "@/hooks/useCombate";
import { useI18n } from "@/lib/i18n";
import { sfxAviso10s, sfxFalta, sfxGanador, sfxGong, sfxPuntoChung, sfxPuntoHong } from "@/lib/sfx";
import type { CombatePorRondas } from "@/reglamentos";
import { CabeceraPantalla, PantallaLlave, PiePantalla, ProximosLlave, useSonido } from "./comun";
import { Resultados, RondasGanadas, useParada } from "./RondasMarcador";
import { decisionDe, nombreDe, rondaDe, type Lado, type RondasState } from "./rondas";

/** Lo que hace sonar la pantalla. Son valores y no avisos: reconectar no repite nada. */
function loQueSuena(state: RondasState) {
  return {
    fase: state.fase,
    activo: state.activo,
    segundos: state.segundos,
    hong: state.cuentas.hong.puntos,
    chung: state.cuentas.chung.puntos,
    faltas: state.cuentas.hong.faltas + state.cuentas.chung.faltas,
    ganador: Boolean(state.ganadorManualColor),
  };
}

function sonar(antes: ReturnType<typeof loQueSuena>, ahora: ReturnType<typeof loQueSuena>) {
  const paroLaRonda = antes.fase === "ronda" && ahora.fase === "cierre";
  const acaboElDescanso = antes.fase === "descanso" && ahora.fase === "ronda";
  if (ahora.ganador && !antes.ganador) sfxGanador();
  else if (paroLaRonda || acaboElDescanso) sfxGong();
  // El punto de una falta es del rival: suena la falta, y no el punto.
  else if (ahora.faltas > antes.faltas) sfxFalta();
  else if (ahora.hong > antes.hong) sfxPuntoHong();
  else if (ahora.chung > antes.chung) sfxPuntoChung();
  else if (ahora.activo && antes.segundos > 10 && ahora.segundos <= 10) sfxAviso10s();
}

function LadoPantalla({ state, reglas, color, apagado }: {
  state: RondasState; reglas: CombatePorRondas; color: Lado; apagado: boolean;
}) {
  const { puntos, faltas } = state.cuentas[color];
  return (
    <section className={`rondas-lado ${color}`}>
      <div className="rondas-nombre">{state.ganadorManualColor === color && "🏆 "}{nombreDe(state, color)}</div>
      <RondasGanadas ganadas={state.ganadas[color]} reglas={reglas} color={color} />
      <div key={puntos} className={`proy-score boom ${color}`} style={{ opacity: apagado ? 0.3 : 1 }}>
        {puntos}
      </div>
      <div className={`rondas-faltas ${faltas > 0 ? "hay" : ""}`}>{reglas.faltas.gamjeum.nombre} {faltas}</div>
    </section>
  );
}

export default function RondasPantalla({ state, reglas, tatamiId, connected }: {
  state: RondasState; reglas: CombatePorRondas; tatamiId: string; connected: boolean;
}) {
  const { t, idioma } = useI18n();
  const sonido = useSonido();
  const [suena] = sonido;
  const parada = useParada(state, reglas);

  const antesRef = useRef(loQueSuena(state));
  useEffect(() => {
    const ahora = loQueSuena(state);
    if (suena) sonar(antesRef.current, ahora);
    antesRef.current = ahora;
  }, [state, suena]);

  if (state._mostrar_arbol && state._llave_arbol) {
    return <PantallaLlave state={state} tatamiId={tatamiId} connected={connected} />;
  }

  const ganado = Boolean(state.ganadorManualColor);
  const descanso = state.fase === "descanso" && !ganado;
  const ultima = state.rondas.at(-1);
  const reloj = !state.activo || descanso ? "pause"
    : state.segundos <= 5 ? "urgente-5"
    : state.segundos <= 10 ? "urgente"
    : "activo";
  const estado = ganado ? decisionDe(state, idioma)
    : descanso ? t("tat.r.descanso")
    : parada;

  return (
    <div style={{ height: "100dvh", display: "flex", flexDirection: "column", overflow: "hidden", position: "relative" }}>
      <div className="rondas-tablero">
        <LadoPantalla state={state} reglas={reglas} color="hong" apagado={descanso} />
        <div className="rondas-centro">
          <CabeceraPantalla state={state} tatamiId={tatamiId} />
          <div className={`crono-display ${reloj}`}>{formatTime(state.segundos)}</div>
          <div className={`rondas-estado ${estado ? "avisa" : ""}`}>
            {estado || rondaDe(reglas, state.ronda).pantalla[idioma]}
          </div>
          <div className="rondas-aviso">
            {descanso && ultima && t("tat.r.rondaPara", {
              ronda: rondaDe(reglas, ultima.id).boton[idioma], nombre: nombreDe(state, ultima.ganador),
            })}
          </div>
          <Resultados state={state} reglas={reglas} />
          {state._combate_llave && (
            <div className="rondas-llave">{state._combate_llave.nombre} · {state._combate_llave.ronda_nombre}</div>
          )}
        </div>
        <LadoPantalla state={state} reglas={reglas} color="chung" apagado={descanso} />
      </div>
      <ProximosLlave proximos={state._proximos_llave} />
      <PiePantalla tatamiId={tatamiId} connected={connected} sonido={sonido} />
    </div>
  );
}
