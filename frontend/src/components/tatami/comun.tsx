"use client";

// ═════════════════════════════════════════════════════════════════════════════
// Lo del tatami que es igual con cualquier reglamento de combate.
// ═════════════════════════════════════════════════════════════════════════════

import { useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { formatTime, type CombateComun, type HistorialEntry, type LogEntry } from "@/hooks/useCombate";
import { activarAudio } from "@/lib/sfx";
import type { ConfirmData } from "@/components/AlertSystem";
import BracketTree from "@/components/BracketTree";
import Logo from "@/components/Logo";
import PanelColapsable from "@/components/PanelColapsable";
import PodioLlave from "@/components/PodioLlave";
import { useI18n } from "@/lib/i18n";

export type Enviar = (accion: string, datos?: Record<string, unknown>) => void;
export type Preguntar = (data: ConfirmData) => void;
export type Avisar = (ico: string, txt: string) => void;
/** Lo último que resolvió la mesa de lo apuntado sin conexión. */
export type RegistroResuelto = { rol: string; aplicado: boolean; n: number } | null;

export function competidoresConNombre(state: CombateComun): boolean {
  const hong = state.nombreHong?.trim();
  const chung = state.nombreChung?.trim();
  return Boolean(hong && chung && hong !== "Hong" && chung !== "Chung");
}

// ─── Crono Display ────────────────────────────────────────────────────────────
export function CronoDisplay({ segundos, activo, big = false }: {
  segundos: number; activo: boolean; segundosMax?: number; big?: boolean;
}) {
  const cls = !activo ? "pause"
    : segundos <= 5 ? "urgente-5"
    : segundos <= 10 ? "urgente"
    : "activo";
  return (
    <div
      className={`crono-display ${cls}`}
      style={{ fontSize: big ? "clamp(3rem,7vw,6rem)" : "2rem" }}
    >
      {formatTime(segundos)}
    </div>
  );
}

// ─── Pantalla pública ────────────────────────────────────────────────────────

/** El sonido, apagado hasta que alguien lo toque: los navegadores no dejan sonar antes. */
export function useSonido(): [boolean, () => void] {
  const [suena, setSuena] = useState(false);
  return [suena, () => {
    if (!suena) activarAudio();
    setSuena(!suena);
  }];
}

/** La llave entera, antes de un combate o entre dos. */
export function PantallaLlave({ state, tatamiId, connected }: {
  state: CombateComun; tatamiId: string; connected: boolean;
}) {
  const { t } = useI18n();
  const arbol = state._llave_arbol;
  if (!arbol) return null;
  return (
    <div style={{ height: "100dvh", display: "flex", flexDirection: "column", overflow: "hidden" }}>
      <div style={{
        textAlign: "center", padding: "12px 20px",
        borderBottom: "1px solid var(--border)", background: "var(--bg-card)",
      }}>
        <Logo fontSize="clamp(1.4rem, 3.5vw, 1.8rem)" />
        {state._campeonato_nombre && (
          <div style={{
            fontSize: "0.82rem", color: "var(--text-muted)", fontWeight: 700,
            textTransform: "uppercase", letterSpacing: "0.12em", marginTop: 2,
          }}>{state._campeonato_nombre} · {t("camp.tatami")} {tatamiId}</div>
        )}
        <div style={{
          fontFamily: "var(--font-display)", fontSize: "clamp(1.6rem,3.5vw,3rem)",
          color: "var(--gold)", letterSpacing: "0.1em", lineHeight: 1.05, marginTop: 6,
        }}>
          {arbol.nombre}
        </div>
        {state._combate_llave && (
          <div style={{
            fontSize: "clamp(0.82rem,1.4vw,1rem)", color: "var(--text)",
            fontWeight: 700, marginTop: 4,
          }}>
            {t("tat.pant.proximo")} ({state._combate_llave.ronda_nombre}):{" "}
            <span style={{ color: "var(--hong-light)" }}>{state._combate_llave.comp1.nombre}</span>
            {" vs "}
            <span style={{ color: "var(--chung-light)" }}>{state._combate_llave.comp2.nombre}</span>
          </div>
        )}
      </div>
      <div style={{ flex: 1, overflowY: "auto", padding: "clamp(10px,2vh,24px) clamp(12px,2vw,28px)" }}>
        {arbol.estructura.campeon && (
          <div style={{ marginBottom: "clamp(14px,3vh,28px)" }}>
            <PodioLlave estructura={arbol.estructura} grande titulo={t("tat.pant.podioFinal")} />
          </div>
        )}
        <BracketTree
          estructura={arbol.estructura}
          variant="pantalla"
          destacar={state._combate_llave
            ? { ronda: state._combate_llave.ronda, partido: state._combate_llave.partido }
            : null}
        />
      </div>
      <PiePantalla tatamiId={tatamiId} connected={connected} />
    </div>
  );
}

/** El logo, el campeonato, el tatami y el número del combate. */
export function CabeceraPantalla({ state, tatamiId }: { state: CombateComun; tatamiId: string }) {
  const { t } = useI18n();
  return (
    <>
      {/* Logo encima del nombre del campeonato — protagonista del centro */}
      <Logo
        soloImagen
        fontSize="clamp(3.2rem, 16vh, 10.5rem)"
        style={{ marginBottom: 8 }}
      />
      {state._campeonato_nombre && (
        <div style={{
          fontSize: "clamp(0.75rem,1.2vw,0.9rem)", color: "var(--text-muted)",
          fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.14em",
          marginBottom: 4,
        }}>
          {state._campeonato_nombre}
        </div>
      )}
      <div style={{
        fontSize: "clamp(2rem,4vw,3.5rem)", fontFamily: "var(--font-display)",
        color: "var(--gold)", letterSpacing: "0.15em", marginBottom: 4,
        lineHeight: 1
      }}>
        {t("tat.tatamiMayus")} {tatamiId}
      </div>
      {typeof state._num_combate === "number" && state._num_combate > 0 && (
        <div style={{
          fontSize: "clamp(0.78rem,1.4vw,1rem)", fontWeight: 800,
          color: "var(--text-muted)", textTransform: "uppercase",
          letterSpacing: "0.18em", marginBottom: 10,
        }}>
          {t("tat.combateNumPant", { n: state._num_combate })}
        </div>
      )}
    </>
  );
}

/** Los próximos combates de la llave, para que se vayan preparando. */
export function ProximosLlave({ proximos = [] }: { proximos?: CombateComun["_proximos_llave"] }) {
  const { t } = useI18n();
  if (proximos.length === 0) return null;
  return (
    <div style={{
      display: "flex", gap: "clamp(10px,2vw,24px)", alignItems: "center",
      justifyContent: "center", flexWrap: "wrap", padding: "7px 16px",
      borderTop: "1px solid var(--border)",
      fontSize: "clamp(0.8rem,1.4vw,1rem)",
    }}>
      <span style={{ color: "var(--gold)", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.12em" }}>
        {t("tat.pant.proximos")}
      </span>
      {proximos.map((p, i) => (
        <span key={`${p.comp1}-${p.comp2}-${i}`} style={{ color: "var(--text-muted)", whiteSpace: "nowrap" }}>
          <span style={{ color: "var(--hong-light)", fontWeight: 700 }}>{p.comp1}</span>
          {" vs "}
          <span style={{ color: "var(--chung-light)", fontWeight: 700 }}>{p.comp2}</span>
          <span style={{ color: "var(--text-dim)" }}> ({p.ronda_nombre})</span>
        </span>
      ))}
    </div>
  );
}

export function PiePantalla({ tatamiId, connected, sonido }: {
  tatamiId: string; connected: boolean;
  /** Si suena, y el botón que lo cambia. Sin él no se ofrece. */
  sonido?: [boolean, () => void];
}) {
  const { t } = useI18n();
  const [suena, alternar] = sonido ?? [];
  const red = (
    <span>
      <span className={`status-dot ${connected ? "online" : "offline"}`} />
      {connected ? t("tat.envivo") : t("tat.desconectado")}
    </span>
  );
  return (
    <div style={{
      display: "flex", justifyContent: "space-between", alignItems: "center",
      padding: "8px 24px", borderTop: "1px solid var(--border)",
      fontSize: "0.85rem", color: "var(--text-dim)",
    }}>
      <Logo fontSize="1.1rem" />
      <span>{t("camp.tatami")} {tatamiId}</span>
      {sonido ? (
        <span style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <button
            type="button"
            onClick={alternar}
            title={suena ? t("tat.pant.sonidoOnTitle") : t("tat.pant.sonidoOffTitle")}
            style={{
              background: "none", border: "1px solid var(--border)",
              borderRadius: "var(--radius-sm)", padding: "3px 10px",
              color: suena ? "var(--gold)" : "var(--text-dim)",
              cursor: "pointer", fontSize: "0.82rem", fontFamily: "var(--font-body)",
              fontWeight: 700,
            }}
          >
            {suena ? t("tat.pant.sonidoOn") : t("tat.pant.sonidoOff")}
          </button>
          {red}
        </span>
      ) : red}
    </div>
  );
}

// ══════════════════════════════════════════════════════════════════════════════
// REGISTRO LOCAL SIN CONEXIÓN
// Si se va el internet, cada juez sigue puntuando en su dispositivo: las
// anotaciones se guardan en localStorage (sobreviven recargas) y al final se
// muestran a la mesa de control, que suma manualmente y el JC da el ganador.
interface EntradaOffline {
  ts: number;
  etiqueta: string;
  color?: "hong" | "chung";
  pts?: number;
}

export function useRegistroOffline(clave: string) {
  const [entradas, setEntradas] = useState<EntradaOffline[]>([]);

  // Carga al montar (en efecto y no en el inicializador para no romper la
  // hidratación de SSR, donde localStorage no existe).
  useEffect(() => {
    try {
      const raw = localStorage.getItem(clave);
      if (raw) setEntradas(JSON.parse(raw));
    } catch { /* almacenamiento no disponible: el registro vive solo en memoria */ }
  }, [clave]);

  // Actualización funcional + escritura inmediata: sin closures viejos, cada
  // cambio queda en localStorage al instante (sobrevive recargas y salidas).
  function persistir(transformar: (prev: EntradaOffline[]) => EntradaOffline[]) {
    setEntradas((prev) => {
      const siguientes = transformar(prev);
      try { localStorage.setItem(clave, JSON.stringify(siguientes)); } catch { /* */ }
      return siguientes;
    });
  }

  return {
    entradas,
    agregar: (e: Omit<EntradaOffline, "ts">) =>
      persistir((prev) => [...prev, { ...e, ts: Date.now() }]),
    deshacer: () => persistir((prev) => prev.slice(0, -1)),
    limpiar: () => persistir(() => []),
  };
}

export function PanelRegistroOffline({
  conectado, entradas, onDeshacer, onLimpiar, descripcion, modo = "completo",
}: {
  conectado: boolean;
  entradas: EntradaOffline[];
  onDeshacer: () => void;
  onLimpiar: () => void;
  descripcion: string;
  /**
   * "resumen": solo aviso + marcador local (va arriba, no estorba).
   * "detalle": lista de anotaciones + deshacer/borrar (va abajo).
   * "completo": ambos.
   */
  modo?: "completo" | "resumen" | "detalle";
}) {
  const { t } = useI18n();
  const [confirmandoBorrado, setConfirmandoBorrado] = useState(false);
  // Visible mientras no haya conexión, o mientras quede un registro pendiente
  // de conciliar con la mesa después de reconectar.
  if (conectado && entradas.length === 0) return null;
  if (modo === "detalle" && entradas.length === 0) return null;

  const verResumen = modo !== "detalle";
  const verDetalle = modo !== "resumen";
  const totalHong = entradas.filter((e) => e.color === "hong").reduce((s, e) => s + (e.pts || 0), 0);
  const totalChung = entradas.filter((e) => e.color === "chung").reduce((s, e) => s + (e.pts || 0), 0);
  const hayPuntos = entradas.some((e) => e.color);
  const hora = (ts: number) =>
    new Date(ts).toLocaleTimeString("es-CO", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

  return (
    <div style={{
      marginBottom: 10, padding: "12px 14px", borderRadius: "var(--radius)",
      border: `2px solid ${conectado ? "var(--gold)" : "var(--red-alert)"}`,
      background: conectado ? "rgba(212,175,55,0.08)" : "rgba(232,0,42,0.08)",
    }}>
      {verResumen ? (
        <>
          <div style={{
            fontWeight: 800, fontSize: "0.9rem", letterSpacing: "0.06em", textTransform: "uppercase",
            color: conectado ? "var(--gold)" : "var(--red-alert)", marginBottom: 6,
          }}>
            {conectado ? t("tat.off.pendiente") : t("tat.off.sinConexion")}
          </div>
          <p style={{ color: "var(--text-muted)", fontSize: "0.875rem", marginBottom: hayPuntos ? 10 : 0 }}>
            {descripcion}
          </p>
          {hayPuntos && (
            <div style={{ display: "flex", gap: 16, justifyContent: "center" }}>
              <div style={{ textAlign: "center" }}>
                <div style={{ fontSize: "0.75rem", color: "var(--hong-light)", fontWeight: 800 }}>HONG</div>
                <div style={{ fontFamily: "var(--font-display)", fontSize: "2rem", color: "var(--hong-vivid)" }}>
                  {totalHong}
                </div>
              </div>
              <div style={{ textAlign: "center" }}>
                <div style={{ fontSize: "0.75rem", color: "var(--chung-light)", fontWeight: 800 }}>CHUNG</div>
                <div style={{ fontFamily: "var(--font-display)", fontSize: "2rem", color: "var(--chung-vivid)" }}>
                  {totalChung}
                </div>
              </div>
            </div>
          )}
        </>
      ) : (
        <div style={{
          fontWeight: 800, fontSize: "0.88rem", letterSpacing: "0.06em", textTransform: "uppercase",
          color: conectado ? "var(--gold)" : "var(--red-alert)", marginBottom: 8,
        }}>
          {t("tat.off.registro", { n: entradas.length })}
        </div>
      )}

      {verDetalle && entradas.length > 0 && (
        <>
          <div style={{ maxHeight: 160, overflowY: "auto", margin: "10px 0", display: "flex", flexDirection: "column", gap: 2 }}>
            {[...entradas].reverse().map((e) => (
              <div key={e.ts} style={{ fontSize: "0.85rem", color: "var(--text-muted)", display: "flex", gap: 8 }}>
                <span style={{ fontFamily: "var(--font-mono)", color: "var(--text-dim)" }}>{hora(e.ts)}</span>
                {e.color && (
                  <span style={{ color: e.color === "hong" ? "var(--hong-light)" : "var(--chung-light)", fontWeight: 700 }}>
                    {e.color === "hong" ? "HONG" : "CHUNG"}
                  </span>
                )}
                <span>{e.etiqueta}</span>
              </div>
            ))}
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button className="btn btn-sm" onClick={onDeshacer}>{t("tat.off.deshacerUltimo")}</button>
            {confirmandoBorrado ? (
              <>
                <button className="btn btn-sm btn-danger" onClick={() => { onLimpiar(); setConfirmandoBorrado(false); }}>
                  {t("tat.off.siBorrar")}
                </button>
                <button className="btn btn-sm" onClick={() => setConfirmandoBorrado(false)}>{t("comun.cancelar")}</button>
              </>
            ) : (
              <button className="btn btn-sm btn-danger" onClick={() => setConfirmandoBorrado(true)}>
                {t("tat.off.borrar")}
              </button>
            )}
          </div>
        </>
      )}
    </div>
  );
}

/**
 * La libreta de un juez de esquina: al reconectar se manda sola a la mesa, y se
 * limpia cuando el Juez Central la resuelve.
 */
export function useLibretaDeJuez({ rol, connected, enviarEvento, onFlash, registroResuelto }: {
  rol: string; connected: boolean; enviarEvento: Enviar; onFlash: Avisar; registroResuelto?: RegistroResuelto;
}) {
  const { t } = useI18n();
  const params = useParams();
  const offline = useRegistroOffline(`dinamyt_offline_${params.id}_${rol}`);

  // Al RECONECTAR, el registro local se envía SOLO a la mesa como propuesta:
  // el Juez Central lo aplica o lo descarta (adiós al reingreso manual).
  const propuestoRef = useRef(false);
  useEffect(() => {
    if (!connected) { propuestoRef.current = false; return; }
    if (propuestoRef.current) return;
    const puntos = offline.entradas.filter((e) => e.color && (e.pts || 0) > 0);
    if (puntos.length === 0) return;
    propuestoRef.current = true;
    enviarEvento("proponer_registro_local", { entradas: puntos });
    onFlash("📤", t("tat.flash.registroEnviado"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [connected, offline.entradas.length]);

  // La mesa resolvió mi registro: limpiar la libreta local y avisar
  const ultimoResueltoRef = useRef(0);
  useEffect(() => {
    if (!registroResuelto || registroResuelto.rol !== rol) return;
    if (registroResuelto.n === ultimoResueltoRef.current) return;
    ultimoResueltoRef.current = registroResuelto.n;
    offline.limpiar();
    onFlash(
      registroResuelto.aplicado ? "✅" : "🗑",
      registroResuelto.aplicado ? t("tat.flash.mesaAplico") : t("tat.flash.mesaDescarto"),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [registroResuelto]);

  return offline;
}

/** Lo que los jueces apuntaron sin conexión, hasta que la mesa lo resuelva. */
export function RegistrosPorResolver({ state, enviarEvento, onShowConfirm, sePuedeAplicar = true }: {
  state: CombateComun; enviarEvento: Enviar; onShowConfirm: Preguntar;
  /** Donde un punto es de varios jueces, lo que apuntó uno solo se lee, pero no se suma. */
  sePuedeAplicar?: boolean;
}) {
  const { t } = useI18n();
  const propuestas = state._propuestas_local ?? {};
  if (Object.keys(propuestas).length === 0) return null;
  return (
    <div className="card" style={{ marginBottom: 10, borderColor: "var(--orange)", padding: "10px 14px" }}>
      <div className="card-title" style={{ color: "var(--orange)" }}>
        {t("tat.jc.propuestas.titulo")}
      </div>
      <p style={{ color: "var(--text-muted)", fontSize: "0.82rem", marginBottom: 8 }}>
        {t(sePuedeAplicar ? "tat.jc.propuestas.desc" : "tat.r.propuestas.desc")}
      </p>
      {Object.entries(propuestas).map(([rolJuez, prop]) => (
        <div key={rolJuez} style={{ marginBottom: 8, paddingBottom: 8, borderBottom: "1px solid var(--border)" }}>
          <div style={{ fontWeight: 800, fontSize: "0.9rem", marginBottom: 4 }}>
            {rolJuez.toUpperCase()}{prop.nombre ? ` · ${prop.nombre}` : ""} — {prop.entradas.length} {t("tat.jc.propuestas.anotaciones")}
          </div>
          <div style={{ maxHeight: 96, overflowY: "auto", fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: 6 }}>
            {prop.entradas.map((e, i) => (
              <div key={`${e.ts}-${i}`}>
                <span style={{ color: e.color === "hong" ? "var(--hong-light)" : "var(--chung-light)", fontWeight: 700 }}>
                  {e.color === "hong" ? "HONG" : "CHUNG"}
                </span>
                {" "}{e.etiqueta}
                {e.ts ? (
                  <span style={{ color: "var(--text-dim)" }}>
                    {" · "}
                    {new Date(e.ts).toLocaleTimeString("es-CO", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false })}
                  </span>
                ) : null}
              </div>
            ))}
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {sePuedeAplicar && (
              <button
                className="btn btn-sm btn-primary"
                onClick={() => onShowConfirm({
                  titulo: t("tat.jc.aplicarReg.titulo"),
                  mensaje: t("tat.jc.aplicarReg.mensaje", { n: prop.entradas.length, rol: rolJuez.toUpperCase() }),
                  tipo: "advertencia",
                  confirmLabel: t("tat.jc.aplicarReg.confirmar"),
                  cancelLabel: t("comun.cancelar"),
                  onConfirm: () => enviarEvento("resolver_registro_local", { rol: rolJuez, aplicar: true }),
                })}
              >
                {t("tat.jc.aplicarBtn")}
              </button>
            )}
            <button
              className="btn btn-sm btn-danger"
              onClick={() => onShowConfirm({
                titulo: t("tat.jc.descartarReg.titulo"),
                mensaje: t("tat.jc.descartarReg.mensaje", { rol: rolJuez.toUpperCase() }),
                tipo: "peligro",
                confirmLabel: t("tat.jc.descartarReg.confirmar"),
                cancelLabel: t("comun.cancelar"),
                onConfirm: () => enviarEvento("resolver_registro_local", { rol: rolJuez, aplicar: false }),
              })}
            >
              {t("tat.jc.descartarBtn")}
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}

// ─── Juez de esquina ─────────────────────────────────────────────────────────

/** Un papel que sobra en la configuración actual (ej: j3 en un combate de 2 jueces). */
export function JuezSinSitio({ rol, jueces }: { rol: string; jueces: number }) {
  const { t } = useI18n();
  return (
    <div style={{ padding: 40, textAlign: "center", color: "var(--text-dim)" }}>
      <p style={{ fontSize: "1.4rem", marginBottom: 8 }}>
        {t("tat.juez.noParticipa", { rol: rol.toUpperCase() })}
      </p>
      <p style={{ fontSize: "0.9rem" }}>
        {t("tat.juez.noParticipaDesc", { n: jueces })}
      </p>
    </div>
  );
}

// ─── Juez Central ────────────────────────────────────────────────────────────

// Inputs de nombres con estado local + debounce. El estado del combate vive en
// el servidor, pero atar el value del input al eco del socket hace que cada
// tecla espere el viaje de ida y vuelta: con latencia real se traga letras.
// Aquí la letra aparece al instante y el envío se agrupa (pausa de 500 ms o blur).
export function NombresCombate({ nombreHong, nombreChung, enviarEvento, disabled }: {
  nombreHong: string;
  nombreChung: string;
  enviarEvento: (accion: string, datos?: Record<string, unknown>) => void;
  disabled?: boolean;
}) {
  const { t } = useI18n();
  const aDraft = (v: string, def: string) => (v === def ? "" : v);
  const [hong, setHong] = useState(() => aDraft(nombreHong, "Hong"));
  const [chung, setChung] = useState(() => aDraft(nombreChung, "Chung"));
  const editandoRef = useRef(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const draftsRef = useRef({ hong, chung });
  draftsRef.current = { hong, chung };
  const serverRef = useRef({ nombreHong, nombreChung });
  serverRef.current = { nombreHong, nombreChung };

  // Adoptar cambios del servidor solo cuando no se está escribiendo
  // (ej. otra pantalla activa una llave y los nombres llegan solos)
  useEffect(() => {
    if (!editandoRef.current) {
      setHong(aDraft(nombreHong, "Hong"));
      setChung(aDraft(nombreChung, "Chung"));
    }
  }, [nombreHong, nombreChung]);

  useEffect(() => () => { if (timerRef.current) clearTimeout(timerRef.current); }, []);

  const commit = () => {
    const payload = {
      nombreHong: draftsRef.current.hong || "Hong",
      nombreChung: draftsRef.current.chung || "Chung",
    };
    if (payload.nombreHong === serverRef.current.nombreHong &&
        payload.nombreChung === serverRef.current.nombreChung) return;
    enviarEvento("nombres", payload);
  };

  const programarCommit = () => {
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = setTimeout(commit, 500);
  };

  const onBlur = () => {
    editandoRef.current = false;
    if (timerRef.current) clearTimeout(timerRef.current);
    commit();
  };

  return (
    <div className="grid-2" style={{ marginBottom: 10 }}>
      <input className="input" placeholder={t("tat.jc.nombreHong")} value={hong}
        disabled={disabled}
        onFocus={() => { editandoRef.current = true; }}
        onBlur={onBlur}
        onChange={(e) => { setHong(e.target.value); programarCommit(); }}
        style={{
          borderColor: !hong ? "var(--hong-border)" : "var(--green-border)",
          textAlign: "center", fontWeight: 700, color: "var(--hong-light)",
          opacity: disabled ? 0.6 : 1,
        }} />
      <input className="input" placeholder={t("tat.jc.nombreChung")} value={chung}
        disabled={disabled}
        onFocus={() => { editandoRef.current = true; }}
        onBlur={onBlur}
        onChange={(e) => { setChung(e.target.value); programarCommit(); }}
        style={{
          borderColor: !chung ? "var(--chung-border)" : "var(--green-border)",
          textAlign: "center", fontWeight: 700, color: "var(--chung-light)",
          opacity: disabled ? 0.6 : 1,
        }} />
    </div>
  );
}

/** Guardar el combate o empezarlo de cero, preguntando antes. */
export function useCierre({ enviarEvento, onFlash, onShowConfirm }: {
  enviarEvento: Enviar; onFlash: Avisar; onShowConfirm: Preguntar;
}) {
  const { t } = useI18n();

  function guardar() {
    onShowConfirm({
      titulo: t("tat.jc.guardarNuevo.titulo"),
      mensaje: t("tat.jc.guardarNuevo.mensaje"),
      tipo: "advertencia",
      confirmLabel: t("tat.guardarNuevoLabel"),
      cancelLabel: t("comun.cancelar"),
      onConfirm: () => {
        onFlash("📁", t("tat.flash.combateGuardado"));
        enviarEvento("nuevo_combate");
      },
    });
  }

  function reiniciar() {
    onShowConfirm({
      titulo: t("tat.jc.reiniciarMarcador.titulo"),
      mensaje: t("tat.jc.reiniciarMarcador.mensaje"),
      tipo: "peligro",
      confirmLabel: t("tat.reiniciarLabel"),
      onConfirm: () => enviarEvento("reset"),
    });
  }

  return { guardar, reiniciar };
}

/** Los puntos y las faltas, uno a uno: se anula el que sea y no solo el último. */
export function HistorialAnulable({
  state, entradas, titulo, nota, bloqueado, enviarEvento, onShowConfirm,
}: {
  state: CombateComun;
  /** Las que se enseñan; las decisiones no se anulan aquí. */
  entradas: HistorialEntry[];
  titulo: string; nota: string; bloqueado: boolean;
  enviarEvento: Enviar; onShowConfirm: Preguntar;
}) {
  const { t } = useI18n();
  const anulables = entradas.filter((h) => !h.esDecision);
  if (anulables.length === 0) return null;
  return (
    <PanelColapsable
      titulo={titulo}
      icono="⛔"
      acento="rojo"
      badge={String(anulables.length)}
    >
      <div style={{ maxHeight: 240, overflowY: "auto", marginTop: 6, display: "flex", flexDirection: "column", gap: 2 }}>
        {[...anulables].reverse().map((h) => {
          const idx = state.historial.indexOf(h);
          const hora = h.momento
            ? new Date(h.momento).toLocaleTimeString("es-CO", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false })
            : "—";
          return (
            <div
              key={`${h.momento || "h"}-${idx}`}
              style={{
                display: "flex", alignItems: "center", gap: 8, fontSize: "0.84rem",
                padding: "3px 0", borderBottom: "1px solid var(--border)",
              }}
            >
              <span style={{ fontFamily: "var(--font-mono)", color: "var(--text-dim)", flexShrink: 0, fontSize: "0.78rem" }}>
                {hora}
              </span>
              <span style={{ color: h.color === "hong" ? "var(--hong-light)" : "var(--chung-light)", fontWeight: 700, flexShrink: 0 }}>
                {h.color === "hong" ? "HONG" : "CHUNG"}
              </span>
              <span style={{ flex: 1, minWidth: 0, color: "var(--text-muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                {h.pts > 0 ? `+${h.pts}` : h.pts} {h.nombre} · {h.juez_asignacion || h.juez.toUpperCase()}
              </span>
              <button
                className="btn btn-sm btn-danger"
                style={{ padding: "2px 8px", minHeight: 26, fontSize: "0.78rem", flexShrink: 0, opacity: bloqueado ? 0.5 : 1 }}
                disabled={bloqueado}
                onClick={() => onShowConfirm({
                  titulo: t("tat.jc.anular.titulo"),
                  mensaje: t("tat.jc.anular.mensaje", {
                    punto: h.nombre,
                    pts: h.pts > 0 ? `+${h.pts}` : h.pts,
                    juez: (h.juez_asignacion || h.juez).toString().toUpperCase(),
                    nombre: h.color === "hong" ? state.nombreHong : state.nombreChung,
                  }),
                  tipo: "peligro",
                  confirmLabel: t("tat.jc.anular.confirmar"),
                  cancelLabel: t("comun.cancelar"),
                  onConfirm: () => enviarEvento("anular_entrada", {
                    idx,
                    firma: { juez: h.juez, color: h.color, pts: h.pts, momento: h.momento },
                  }),
                })}
              >
                {t("tat.jc.anularBtn")}
              </button>
            </div>
          );
        })}
      </div>
      <p style={{ color: "var(--text-dim)", fontSize: "0.78rem", marginTop: 6 }}>
        {nota}
      </p>
    </PanelColapsable>
  );
}

/**
 * El registro entero, de inicio a fin: la hora real de cada acción y el tiempo del
 * cronómetro en ese momento, para ubicarla en el reloj.
 */
export function RegistroCombate({ log }: { log: LogEntry[] }) {
  const { t } = useI18n();
  if (log.length === 0) return null;
  return (
    <PanelColapsable titulo={t("tat.jc.log.titulo")} icono="📜" badge={String(log.length)}>
      <div style={{ maxHeight: 280, overflowY: "auto", fontSize: "0.84rem", marginTop: 6 }}>
        {log.map((l, i) => (
          <div
            key={`${l.ts}-${i}`}
            style={{
              padding: "3px 0", borderBottom: "1px solid var(--border)",
              display: "flex", gap: 8, alignItems: "baseline",
              color: l.color === "hong" ? "var(--hong-light)"
                : l.color === "chung" ? "var(--chung-light)"
                : "var(--text-muted)",
            }}
          >
            <span style={{
              fontFamily: "var(--font-mono)", color: "var(--text-dim)",
              flexShrink: 0, fontSize: "0.78rem",
            }}>
              {new Date(l.ts).toLocaleTimeString("es-CO", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false })}
            </span>
            {typeof l.crono === "number" && (
              <span
                title={l.cronoActivo ? t("tat.jc.cronoCorriendo") : t("tat.jc.cronoPausa")}
                style={{
                  fontFamily: "var(--font-mono)", flexShrink: 0, fontSize: "0.78rem",
                  color: l.cronoActivo ? "var(--green)" : "var(--text-dim)",
                }}
              >
                {l.cronoActivo ? "⏱" : "⏸"} {formatTime(l.crono)}
              </span>
            )}
            <span>{l.txt}</span>
          </div>
        ))}
      </div>
      <p style={{ color: "var(--text-dim)", fontSize: "0.78rem", marginTop: 6 }}>
        {t("tat.jc.log.nota")}
      </p>
    </PanelColapsable>
  );
}
