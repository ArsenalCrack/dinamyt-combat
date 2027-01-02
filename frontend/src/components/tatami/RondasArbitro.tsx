"use client";

/** La mesa del Juez Central en un combate por rondas. */

import { useState, type ReactNode } from "react";
import type { FaltaFlashData } from "@/components/AlertSystem";
import LlavePanel from "@/components/LlavePanel";
import PanelColapsable from "@/components/PanelColapsable";
import { formatTime } from "@/hooks/useCombate";
import { useI18n } from "@/lib/i18n";
import { opcionesJueces, reglamento, type CombatePorRondas } from "@/reglamentos";
import {
  competidoresConNombre, CronoDisplay, HistorialAnulable, NombresCombate, PanelRegistroOffline,
  RegistroCombate, RegistrosPorResolver, useCierre, useRegistroOffline,
  type Avisar, type Enviar, type Preguntar,
} from "./comun";
import { Resultados, RondasGanadas, useParada } from "./RondasMarcador";
import { decisionDe, LADOS, nombreDe, RIVAL, rondaDe, type Lado, type RondasState } from "./rondas";

interface Mesa {
  state: RondasState;
  reglas: CombatePorRondas;
  /** Sin servidor no hay a quién mandarle nada: al volver, llegaría tarde. */
  connected: boolean;
  enviarEvento: Enviar;
  onShowConfirm: Preguntar;
}

const EMOJI: Record<Lado, string> = { hong: "🔴", chung: "🔵" };

/** Lo que toca hacer ahora. Siempre en el mismo sitio, con un solo botón principal. */
function Mando({ state, reglas, connected, enviarEvento, onShowConfirm, onFlash }: Mesa & { onFlash: Avisar }) {
  const { t, idioma } = useI18n();
  const { guardar } = useCierre({ enviarEvento, onFlash, onShowConfirm });
  const parada = useParada(state, reglas);
  const ronda = rondaDe(reglas, state.ronda).boton[idioma];
  const ultima = state.rondas.at(-1);
  const rondaUltima = ultima && rondaDe(reglas, ultima.id).boton[idioma];

  const boton = (texto: string, accion: () => void, clase = "btn-outline") => (
    <button key={texto} className={`btn ${clase}`} disabled={!connected} onClick={accion}>{texto}</button>
  );
  const reabrir = rondaUltima && boton(t("tat.r.jc.reabrir", { ronda: rondaUltima }), () => enviarEvento("reabrir"));

  function arrancar() {
    if (competidoresConNombre(state)) return enviarEvento("crono_start");
    onShowConfirm({
      titulo: t("tat.jc.nombresReq.titulo"),
      mensaje: t("tat.jc.nombresReq.crono"),
      tipo: "advertencia",
      solo_ok: true,
      onConfirm: () => {},
    });
  }

  let titulo = "";
  let texto: ReactNode = "";
  let botones: ReactNode;

  if (state.ganadorManualColor) {
    titulo = t("tat.r.jc.gano", { nombre: nombreDe(state, state.ganadorManualColor) });
    texto = decisionDe(state, idioma);
    botones = <>
      {boton(t("tat.guardarNuevoBtn"), guardar, "btn-primary")}
      {boton(t("tat.r.jc.reabrirCombate"), () => enviarEvento("reabrir"))}
    </>;
  } else if (state.fase === "cierre" && state.cierre) {
    const { motivo, ganador, por } = state.cierre;
    const { hong, chung } = state.cuentas;
    titulo = parada ?? "";
    texto = t(`tat.r.jc.por.${por}`, {
      nombre: ganador ? nombreDe(state, ganador) : "",
      rival: ganador ? nombreDe(state, RIVAL[ganador]) : "",
      n: por === "faltas" ? reglas.faltas.gamjeum.maximo : hong.puntos,
      hong: por === "giro" ? hong.giro : hong.puntos,
      chung: por === "giro" ? chung.giro : chung.puntos,
    });
    botones = <>
      {ganador
        ? boton(
            t(state.ganadas[ganador] + 1 === reglas.gana_con ? "tat.r.jc.cerrarCombate" : "tat.r.jc.cerrar",
              { ronda, nombre: nombreDe(state, ganador) }),
            () => enviarEvento("cerrar_ronda"), "btn-primary")
        : LADOS.map((color) => boton(
            t("tat.r.jc.laGana", { nombre: nombreDe(state, color) }),
            () => enviarEvento("cerrar_ronda", { color }), `btn-${color}`,
          ))}
      {(motivo === "diferencia" || motivo === "central")
        && boton(t("tat.r.jc.seguir"), () => enviarEvento("seguir_ronda"))}
    </>;
    if (motivo === "diferencia") texto = <>{texto} {t("tat.r.jc.seguirNota")}</>;
  } else if (state.fase === "descanso") {
    titulo = t("tat.r.descanso");
    texto = ultima && rondaUltima
      && t("tat.r.rondaPara", { ronda: rondaUltima, nombre: nombreDe(state, ultima.ganador) });
    botones = <>
      {boton(t("tat.r.jc.saltarDescanso"), () => enviarEvento("saltar_descanso"), "btn-primary")}
      {state.activo
        ? boton(t("tat.jc.pausa"), () => enviarEvento("crono_pause"))
        : boton(t("tat.r.jc.reanudar"), arrancar)}
      {reabrir}
    </>;
  } else if (!state.empezada) {
    botones = <>
      {boton(t("tat.r.jc.iniciar", { ronda }), arrancar, "btn-primary")}
      {reabrir}
    </>;
  } else if (state.activo) {
    botones = boton(t("tat.jc.pausa"), () => enviarEvento("crono_pause"), "btn-danger");
  } else {
    botones = <>
      {boton(t("tat.r.jc.reanudar"), arrancar, "btn-primary")}
      {boton(t("tat.r.jc.acabar"), () => enviarEvento("acabar_ronda"))}
    </>;
  }

  return (
    <div className="card rondas-mando">
      {titulo && <div className="rondas-mando-titulo">{titulo}</div>}
      {texto && <p>{texto}</p>}
      <div className="rondas-mando-botones">{botones}</div>
    </div>
  );
}

/** Un punto que se añade tras reunirse con los jueces, y lo que marcó uno solo. */
function Correcciones({ state, reglas, connected, enviarEvento }: Omit<Mesa, "onShowConfirm">) {
  const { t, idioma } = useI18n();
  const cerrado = !connected || Boolean(state.ganadorManualColor) || !state.empezada || !competidoresConNombre(state);
  const sueltos = state.empezada ? state.toques.filter((x) => !x.vale && x.ronda === state.ronda) : [];
  return (
    <PanelColapsable
      titulo={t("tat.r.jc.corregir")}
      icono="✎"
      badge={!state.activo && sueltos.length > 0 ? t("tat.r.jc.sueltosN", { n: sueltos.length }) : undefined}
    >
      {sueltos.length > 0 && (
        <div className="rondas-sueltos">
          <div className="card-title">{t("tat.r.jc.sueltos")}</div>
          {sueltos.slice(-8).reverse().map((x) => (
            <div key={x.id}>
              <span>{formatTime(x.tiempo)}</span>
              <strong style={{ color: `var(--${x.color}-light)` }}>{x.color.toUpperCase()} +{x.pts}</strong>
              <span>{Object.values(x.jueces).map((f) => f.juez_asignacion).join(", ")}</span>
            </div>
          ))}
        </div>
      )}
      <div className="grid-2" style={{ marginTop: 6 }}>
        {reglas.puntos_esquina.map((p) => LADOS.map((color) => (
          <button
            key={`${color}${p.pts}`}
            className={`combat-btn ${color}`}
            style={{ opacity: cerrado ? 0.5 : 1 }}
            disabled={cerrado}
            onClick={() => enviarEvento("punto_corregido", { color, pts: p.pts })}
          >
            <span className="pts">+{p.pts}</span>
            <span className="label">{p[idioma]}</span>
          </button>
        )))}
      </div>
      <p className="rondas-nota">{t("tat.r.jc.corregirNota")}</p>
    </PanelColapsable>
  );
}

/** Dar el combate sin esperar a las rondas: una retirada, una descalificación. */
function Decisiones({ state, reglas, connected, enviarEvento, onShowConfirm }: Mesa) {
  const { t, idioma } = useI18n();
  const decisiones = reglas.decisiones.filter((d) => !d.por_rondas);
  const [id, setId] = useState(decisiones[0].id);
  const decision = decisiones.find((d) => d.id === id)!;
  const cerrado = !connected || Boolean(state.ganadorManualColor) || !competidoresConNombre(state);

  function declarar(color: Lado) {
    const [nombre, rival] = [nombreDe(state, color), nombreDe(state, RIVAL[color])];
    onShowConfirm({
      titulo: decision[idioma].toUpperCase(),
      mensaje: decision.descalifica
        ? t("tat.jc.dq.mensaje", {
            nombre: rival, color: `${EMOJI[RIVAL[color]]} ${RIVAL[color].toUpperCase()}`,
            motivo: decision[idioma], rival: nombre,
          })
        : t("tat.jc.declarar.mensaje", { nombre }),
      tipo: decision.descalifica ? "peligro" : "advertencia",
      confirmLabel: t(decision.descalifica ? "tat.jc.dq.confirmar" : "tat.jc.declarar.confirmar"),
      cancelLabel: t("comun.cancelar"),
      onConfirm: () => enviarEvento("declarar_ganador", { color, decision: decision.id }),
    });
  }

  return (
    <PanelColapsable titulo={t("tat.jc.finalizar")} icono="🏁" acento="rojo">
      <select
        className="input"
        aria-label={t("tat.jc.decision")}
        value={id}
        onChange={(e) => setId(e.target.value)}
        disabled={cerrado}
        style={{ margin: "4px 0 8px", textAlign: "center", fontWeight: 700, opacity: cerrado ? 0.5 : 1 }}
      >
        {decisiones.map((d) => <option key={d.id} value={d.id}>{d[idioma]}</option>)}
      </select>
      <div className="grid-2">
        {LADOS.map((color) => (
          <button
            key={color}
            className={`combat-btn ${color}`}
            style={{ opacity: cerrado ? 0.5 : 1 }}
            disabled={cerrado}
            onClick={() => declarar(color)}
          >
            <span className="pts">{reglas.voz_ganador}</span>
            <span className="label">{t(color === "hong" ? "tat.jc.ganadorHong" : "tat.jc.ganadorChung")}</span>
          </button>
        ))}
      </div>
    </PanelColapsable>
  );
}

function Configuracion({ state, reglas, connected, enviarEvento }: Omit<Mesa, "onShowConfirm">) {
  const { t } = useI18n();
  const cerrado = !connected || Boolean(state.ganadorManualColor);
  // La duración es de todo el combate: con la primera ronda en marcha ya no se cambia.
  const yaEmpezo = cerrado || state.empezada || state.rondas.length > 0;
  const opcion = (valor: number, texto: string, puesto: boolean, apagado: boolean, accion: () => void) => (
    <button
      key={valor}
      className="btn btn-sm"
      aria-pressed={puesto}
      disabled={apagado}
      onClick={accion}
      style={{
        opacity: apagado ? 0.45 : 1,
        background: puesto ? "var(--gold-bg)" : undefined,
        borderColor: puesto ? "var(--gold-border)" : undefined,
        color: puesto ? "var(--gold)" : undefined,
      }}
    >{texto}</button>
  );
  return (
    <PanelColapsable
      titulo={t("tat.jc.config")}
      icono="⚙"
      acento="oro"
      badge={`${state.segundosMax}s · ${state.numJueces}J`}
    >
      <p className="rondas-nota" style={{ margin: "4px 0 8px" }}>
        {t("tat.r.jc.formato", { nombre: reglamento(state.reglamento).nombre, n: reglas.rondas.length })}
      </p>
      <div className="rondas-config">
        <span>{t("tat.r.jc.duracion")}</span>
        {reglas.duraciones.map((d) => opcion(
          d, `${d}s`, state.segundosMax === d, yaEmpezo, () => enviarEvento("crono_reset", { segundosMax: d }),
        ))}
        <span>{t("tat.jc.jueces")}</span>
        {opcionesJueces(reglas.jueces).map((n) => opcion(
          n, String(n), state.numJueces === n, cerrado, () => enviarEvento("set_num_jueces", { numJueces: n }),
        ))}
        <button
          className="btn btn-sm btn-outline"
          disabled={cerrado || state.fase !== "ronda" || !state.empezada}
          onClick={() => enviarEvento("crono_reset", { segundosMax: state.segundosMax })}
        >
          {t("tat.r.jc.reiniciarReloj")}
        </button>
      </div>
    </PanelColapsable>
  );
}

export default function RondasArbitro({
  state, reglas, enviarEvento, tatamiDbId, connected, onFlash, onFaltaFlash, onShowConfirm, broadcast,
}: Mesa & {
  tatamiDbId: string; onFlash: Avisar;
  onFaltaFlash: (data: FaltaFlashData) => void;
  broadcast: (data: Record<string, unknown>) => void;
}) {
  const { t, idioma } = useI18n();
  const mesa = { state, reglas, connected, enviarEvento };
  const offline = useRegistroOffline(`dinamyt_offline_${tatamiDbId}_arbitro`);
  const { reiniciar } = useCierre({ enviarEvento, onFlash, onShowConfirm });
  const falta = reglas.faltas.gamjeum;
  const conNombres = competidoresConNombre(state);
  const ganado = Boolean(state.ganadorManualColor);
  const descanso = state.fase === "descanso" && !ganado;
  // Sin conexión, las faltas van a la libreta.
  const sinFaltas = connected && (ganado || !conNombres);
  const alFinal = !connected || (state.fase !== "descanso" && state.segundos <= falta.final_segundos);

  function pitar(color: Lado, final: boolean) {
    const pts = final ? falta.al_rival_final : falta.al_rival;
    const rival = RIVAL[color];
    if (!connected) {
      offline.agregar({ etiqueta: `${falta.nombre} ${color.toUpperCase()}`, color: rival, pts });
      return;
    }
    const data: FaltaFlashData = {
      ico: "🚫",
      // El carácter invisible evita que el celular parta «GAM-JEOM» por el guion.
      titulo: `${falta.nombre.toUpperCase().replace("-", "-\u2060")} #${state.cuentas[color].faltas + 1}`,
      sub: `${EMOJI[color]} ${color.toUpperCase()} · +${pts} ${rival.toUpperCase()}`,
      tipo: "falta",
    };
    onFaltaFlash(data);
    broadcast({ tipo: "falta-flash", ico: data.ico, titulo: data.titulo, sub: data.sub, tipoFalta: data.tipo });
    enviarEvento("gamjeum", { color, final });
  }

  const botonFalta = (color: Lado, final: boolean) => {
    const cerrado = sinFaltas || (final && !alFinal);
    const pts = final ? falta.al_rival_final : falta.al_rival;
    return (
      <button
        key={`${color}${final}`}
        className={`combat-btn ${color}`}
        style={{ opacity: cerrado ? 0.5 : 1 }}
        disabled={cerrado}
        onClick={() => pitar(color, final)}
      >
        <span className="pts" style={{ fontSize: "1.5rem" }}>{falta.nombre} {color.toUpperCase()}</span>
        <span className="label">
          +{pts} {RIVAL[color].toUpperCase()}{final && ` · ${t("tat.r.jc.alFinal", { n: falta.final_segundos })}`}
        </span>
      </button>
    );
  };

  const tarjeta = (color: Lado) => (
    <div className={`card card-${color}`} style={{ textAlign: "center", padding: "10px 8px", minWidth: 0 }}>
      <div className="rondas-juez-nombre" style={{ color: `var(--${color}-light)` }}>{nombreDe(state, color)}</div>
      <div style={{
        fontFamily: "var(--font-display)", fontSize: "3rem", lineHeight: 1.1,
        color: `var(--${color}-vivid)`, opacity: descanso ? 0.4 : 1,
      }}>
        {state.cuentas[color].puntos}
      </div>
      <RondasGanadas ganadas={state.ganadas[color]} reglas={reglas} color={color} />
      <div className={`rondas-faltas ${state.cuentas[color].faltas > 0 ? "hay" : ""}`}>
        {falta.nombre} {state.cuentas[color].faltas}/{falta.maximo}
      </div>
    </div>
  );

  return (
    <div style={{ maxWidth: 780, margin: "0 auto", padding: "10px 14px" }}>
      {/* Sin conexión no se muestran: no se pueden activar ni avanzar. */}
      {connected && (
        <LlavePanel
          tatamiDbId={tatamiDbId}
          combateLlave={state._combate_llave}
          mostrarArbol={Boolean(state._mostrar_arbol)}
          hayArbol={Boolean(state._hay_arbol)}
          enviarEvento={enviarEvento}
          onShowConfirm={onShowConfirm}
        />
      )}

      <PanelRegistroOffline
        modo="resumen"
        conectado={connected}
        entradas={offline.entradas}
        onDeshacer={offline.deshacer}
        onLimpiar={offline.limpiar}
        descripcion={t(connected ? "tat.r.jc.reconectado" : "tat.r.jc.sinConexion")}
      />
      <RegistrosPorResolver
        state={state}
        enviarEvento={enviarEvento}
        onShowConfirm={onShowConfirm}
        sePuedeAplicar={false}
      />

      <NombresCombate
        nombreHong={state.nombreHong}
        nombreChung={state.nombreChung}
        enviarEvento={enviarEvento}
        disabled={ganado}
      />
      {!conNombres && (
        <p style={{ color: "var(--orange)", fontSize: "0.85rem", textAlign: "center", marginBottom: 8 }}>
          {t("tat.jc.ingresaNombres")}
        </p>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "1fr auto 1fr", gap: 8, marginBottom: 8 }}>
        {tarjeta("hong")}
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", minWidth: 100 }}>
          <CronoDisplay segundos={state.segundos} activo={state.activo && !descanso} />
          <div className="rondas-estado">
            {descanso ? t("tat.r.descanso") : rondaDe(reglas, state.ronda).pantalla[idioma]}
          </div>
        </div>
        {tarjeta("chung")}
      </div>
      <Resultados state={state} reglas={reglas} />

      <Mando {...mesa} onShowConfirm={onShowConfirm} onFlash={onFlash} />

      <div className="card-title">{t("tat.r.jc.faltas")}</div>
      <div className="grid-2" style={{ marginBottom: 10 }}>
        {[false, true].map((final) => LADOS.map((color) => botonFalta(color, final)))}
      </div>

      <Correcciones {...mesa} />
      <Configuracion {...mesa} />
      <Decisiones {...mesa} onShowConfirm={onShowConfirm} />
      <HistorialAnulable
        state={state}
        entradas={state.historial.filter((h) => h.ronda === state.ronda)}
        titulo={t("tat.r.jc.historial")}
        nota={t("tat.r.jc.historialNota")}
        bloqueado={ganado || !connected}
        enviarEvento={enviarEvento}
        onShowConfirm={onShowConfirm}
      />
      <RegistroCombate log={state.log} />

      <button
        className="btn btn-danger"
        style={{ width: "100%", margin: "4px 0 10px" }}
        disabled={!connected}
        onClick={reiniciar}
      >
        {t("tat.jc.reinicioTotal")}
      </button>

      <PanelRegistroOffline
        modo="detalle"
        conectado={connected}
        entradas={offline.entradas}
        onDeshacer={offline.deshacer}
        onLimpiar={offline.limpiar}
        descripcion=""
      />
    </div>
  );
}
