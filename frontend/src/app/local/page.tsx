"use client";

// ═════════════════════════════════════════════════════════════════════════════
// PANEL LOCAL DE CONTINGENCIA — Jueces de esquina (combate y figuras)
//
// Funciona 100% en este dispositivo, SIN servidor y SIN conexión: si la red
// del evento falla, cada juez de esquina abre este panel y sigue registrando.
// Las anotaciones se guardan en el dispositivo (sobreviven recargas) con la
// hora de cada acción; al volver la conexión se dictan a la mesa o se
// reingresan por el flujo normal.
// ═════════════════════════════════════════════════════════════════════════════

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Logo from "@/components/Logo";
import { Cargando } from "@/components/Cargando";
import { useI18n } from "@/lib/i18n";
import { idsJueces, recordado, recordar, reglamento, TODOS, type Reglamento } from "@/reglamentos";

interface EntradaLocal {
  ts: number;
  etiqueta: string;
  color?: "hong" | "chung";
  pts?: number;
}

function useRegistroLocal(clave: string) {
  const [entradas, setEntradas] = useState<EntradaLocal[]>([]);

  // Carga al montar / al cambiar de rol o modo (clave distinta)
  useEffect(() => {
    let cancelled = false;
    queueMicrotask(() => {
      if (cancelled) return;
      try {
        const raw = localStorage.getItem(clave);
        setEntradas(raw ? JSON.parse(raw) : []);
      } catch {
        setEntradas([]);
      }
    });
    return () => { cancelled = true; };
  }, [clave]);

  function persistir(transformar: (prev: EntradaLocal[]) => EntradaLocal[]) {
    setEntradas((prev) => {
      const siguientes = transformar(prev);
      try { localStorage.setItem(clave, JSON.stringify(siguientes)); } catch { /* */ }
      return siguientes;
    });
  }

  return {
    entradas,
    agregar: (e: Omit<EntradaLocal, "ts">) =>
      persistir((prev) => [...prev, { ...e, ts: Date.now() }]),
    deshacer: () => persistir((prev) => prev.slice(0, -1)),
    limpiar: () => persistir(() => []),
  };
}

// `es-CO` estaba fijo: la hora del registro salia en formato colombiano aunque
// la pantalla estuviera en ingles. El reloj es de 24 h en los dos, pero la
// etiqueta y el orden los pone el idioma.
function horaDe(ts: number, idioma: string) {
  return new Date(ts).toLocaleTimeString(idioma === "en" ? "en-GB" : "es-CO", {
    hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
  });
}

function ListaRegistro({ registro }: { registro: ReturnType<typeof useRegistroLocal> }) {
  const { t, idioma } = useI18n();
  const [confirmandoBorrado, setConfirmandoBorrado] = useState(false);
  if (registro.entradas.length === 0) {
    return (
      <p style={{ color: "var(--text-dim)", fontSize: "0.88rem", textAlign: "center", padding: "12px 0" }}>
        {t("local.sinAnotaciones")}
      </p>
    );
  }
  return (
    <>
      <div style={{ maxHeight: 240, overflowY: "auto", margin: "10px 0", display: "flex", flexDirection: "column", gap: 2 }}>
        {[...registro.entradas].reverse().map((e, i) => (
          <div key={`${e.ts}-${i}`} style={{ fontSize: "0.875rem", color: "var(--text-muted)", display: "flex", gap: 8, padding: "3px 0", borderBottom: "1px solid var(--border)" }}>
            <span style={{ fontFamily: "var(--font-mono)", color: "var(--text-dim)", flexShrink: 0 }}>{horaDe(e.ts, idioma)}</span>
            {e.color && (
              <span style={{ color: e.color === "hong" ? "var(--hong-light)" : "var(--chung-light)", fontWeight: 700, flexShrink: 0 }}>
                {e.color === "hong" ? "HONG" : "CHUNG"}
              </span>
            )}
            <span>{e.etiqueta}</span>
          </div>
        ))}
      </div>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        <button className="btn btn-sm" onClick={registro.deshacer}>{t("local.deshacer")}</button>
        {confirmandoBorrado ? (
          <>
            <button className="btn btn-sm btn-danger" onClick={() => { registro.limpiar(); setConfirmandoBorrado(false); }}>
              {t("local.borrarConfirmar")}
            </button>
            <button className="btn btn-sm" onClick={() => setConfirmandoBorrado(false)}>{t("comun.cancelar")}</button>
          </>
        ) : (
          <button className="btn btn-sm btn-danger" onClick={() => setConfirmandoBorrado(true)}>
            {t("local.borrar")}
          </button>
        )}
      </div>
    </>
  );
}

// ─── COMBATE LOCAL ────────────────────────────────────────────────────────────
function CombateLocal({ rol, puntos }: { rol: string; puntos: Reglamento["combate"]["puntos_esquina"] }) {
  const { t, idioma } = useI18n();
  const registro = useRegistroLocal(`dinamyt_local_combate_${rol}`);
  const totalHong = registro.entradas.filter((e) => e.color === "hong").reduce((s, e) => s + (e.pts || 0), 0);
  const totalChung = registro.entradas.filter((e) => e.color === "chung").reduce((s, e) => s + (e.pts || 0), 0);

  return (
    <>
      {/* Mis puntos locales */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 10 }}>
        <div className="card card-hong" style={{ textAlign: "center", padding: "10px 8px" }}>
          <div style={{ fontSize: "0.75rem", color: "var(--hong-light)", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.1em" }}>HONG</div>
          <div style={{ fontFamily: "var(--font-display)", fontSize: "2.5rem", color: "var(--hong-vivid)" }}>{totalHong}</div>
          <div style={{ fontSize: "0.75rem", color: "var(--text-dim)" }}>{t("local.misPuntos")}</div>
        </div>
        <div className="card card-chung" style={{ textAlign: "center", padding: "10px 8px" }}>
          <div style={{ fontSize: "0.75rem", color: "var(--chung-light)", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.1em" }}>CHUNG</div>
          <div style={{ fontFamily: "var(--font-display)", fontSize: "2.5rem", color: "var(--chung-vivid)" }}>{totalChung}</div>
          <div style={{ fontSize: "0.75rem", color: "var(--text-dim)" }}>{t("local.misPuntos")}</div>
        </div>
      </div>

      {/* Botones de puntuación (los del panel en red). Se guarda el texto ya
          traducido: este registro se DICTA a la mesa en el idioma en que se lee. */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 12 }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div className="card-title" style={{ color: "var(--hong-light)", textAlign: "center" }}>HONG</div>
          {puntos.map((p) => (
            <button
              key={p.es}
              className="combat-btn hong"
              style={{ minHeight: 76 }}
              onClick={() => registro.agregar({ etiqueta: `+${p.pts} ${p[idioma]}`, color: "hong", pts: p.pts })}
            >
              <span className="pts">+{p.pts}</span>
              <span className="label">{p[idioma]}</span>
            </button>
          ))}
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div className="card-title" style={{ color: "var(--chung-light)", textAlign: "center" }}>CHUNG</div>
          {puntos.map((p) => (
            <button
              key={p.es}
              className="combat-btn chung"
              style={{ minHeight: 76 }}
              onClick={() => registro.agregar({ etiqueta: `+${p.pts} ${p[idioma]}`, color: "chung", pts: p.pts })}
            >
              <span className="pts">+{p.pts}</span>
              <span className="label">{p[idioma]}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="card">
        <div className="card-title">{t("local.registro", { n: registro.entradas.length })}</div>
        <ListaRegistro registro={registro} />
      </div>
    </>
  );
}

// ─── FIGURAS LOCAL ────────────────────────────────────────────────────────────
function FigurasLocal({ rol }: { rol: string }) {
  const { t } = useI18n();
  const registro = useRegistroLocal(`dinamyt_local_figuras_${rol}`);
  const [nombre, setNombre] = useState("");
  const [nota, setNota] = useState("");

  return (
    <>
      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8, marginBottom: 10 }}>
        <div className="card-title">{t("local.anotarNota")}</div>
        <input
          className="input"
          placeholder={t("local.nombrePh")}
          value={nombre}
          onChange={(e) => setNombre(e.target.value)}
        />
        <input
          className="input"
          inputMode="numeric"
          placeholder={t("local.notaPh")}
          value={nota}
          onChange={(e) => {
            // Igual que el input en red: solo números, máximo 3 dígitos y el
            // punto decimal se inserta solo (875 → 8.75, 90 → 9.0)
            const digitos = e.target.value.replace(/\D/g, "").slice(0, 3);
            setNota(digitos.length <= 1 ? digitos : `${digitos[0]}.${digitos.slice(1)}`);
          }}
          style={{ fontFamily: "var(--font-mono)", textAlign: "center", fontSize: "1.2rem" }}
        />
        <button
          className="btn btn-primary"
          disabled={!nombre.trim() || !nota.trim()}
          onClick={() => {
            registro.agregar({ etiqueta: `${nombre.trim()}: ${nota.trim()}` });
            setNombre("");
            setNota("");
          }}
        >
          {t("local.guardarNota")}
        </button>
      </div>

      <div className="card">
        <div className="card-title">{t("local.registro", { n: registro.entradas.length })}</div>
        <ListaRegistro registro={registro} />
      </div>
    </>
  );
}

// ─── PÁGINA ───────────────────────────────────────────────────────────────────
function LocalContent() {
  const { t } = useI18n();
  const router = useRouter();
  const searchParams = useSearchParams();
  const modoInicial = searchParams.get("modo") === "figuras" ? "figuras" : "combate";
  const [modoElegido, setModo] = useState<"combate" | "figuras">(modoInicial);
  const [rolElegido, setRol] = useState<string>("j1");
  // No hay servidor que diga con qué reglamento se compite: el último de este
  // aparato, y se puede cambiar.
  const [reglas, setReglas] = useState(() => reglamento());
  useEffect(() => { queueMicrotask(() => setReglas(recordado())); }, []);

  const figuras = modoElegido === "figuras" ? reglas.figuras : undefined;
  const modo = figuras ? "figuras" : "combate";
  const roles = idsJueces((figuras ?? reglas.combate).jueces.maximo);
  const rol = roles.includes(rolElegido) ? rolElegido : roles[0];

  return (
    <div style={{ maxWidth: 560, margin: "0 auto", padding: "12px 14px", minHeight: "100dvh" }}>
      {/* Top bar */}
      <div style={{
        display: "flex", justifyContent: "space-between", alignItems: "center",
        marginBottom: 10, paddingBottom: 10, borderBottom: "1px solid var(--border)",
      }}>
        <button className="btn btn-ghost btn-sm" onClick={() => router.push("/login")}>{t("local.volver")}</button>
        <Logo fontSize="1.4rem" />
        <span style={{ fontSize: "0.78rem", color: "var(--text-dim)", textTransform: "uppercase", letterSpacing: "0.08em" }}>
          {t("local.panel")}
        </span>
      </div>

      {/* Aviso de contingencia */}
      <div style={{
        marginBottom: 12, padding: "10px 14px", borderRadius: "var(--radius)",
        border: "1px solid var(--gold-border)", background: "var(--gold-bg)",
      }}>
        <div style={{ color: "var(--gold)", fontWeight: 800, fontSize: "0.9rem", letterSpacing: "0.05em", marginBottom: 4 }}>
          {t("local.avisoTitulo")}
        </div>
        <p style={{ color: "var(--text-muted)", fontSize: "0.85rem", margin: 0 }}>
          {t("local.avisoTexto")}
        </p>
      </div>

      {/* Selección de modo y rol */}
      <div className="card" style={{ marginBottom: 12, display: "flex", flexDirection: "column", gap: 10, padding: "12px 14px" }}>
        <select
          className="input"
          aria-label={t("camp.campos.reglamento")}
          value={reglas.id}
          onChange={(e) => {
            recordar(e.target.value);
            setReglas(reglamento(e.target.value));
          }}
        >
          {TODOS.map((r) => <option key={r.id} value={r.id}>{r.nombre}</option>)}
        </select>
        {reglas.figuras && <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <span style={{ color: "var(--text-muted)", fontSize: "0.85rem", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.08em" }}>{t("local.modo")}</span>
          <button
            className={`btn btn-sm ${modo === "combate" ? "btn-primary" : ""}`}
            onClick={() => setModo("combate")}
          >
            🥋 {t("res.modCombate")}
          </button>
          <button
            className={`btn btn-sm ${modo === "figuras" ? "btn-primary" : ""}`}
            onClick={() => setModo("figuras")}
          >
            🥇 {t("res.modFiguras")}
          </button>
        </div>}
        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <span style={{ color: "var(--text-muted)", fontSize: "0.85rem", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.08em" }}>{t("local.soy")}</span>
          {roles.map((r) => (
            <button
              key={r}
              className={`btn btn-sm ${rol === r ? "btn-primary" : ""}`}
              onClick={() => setRol(r)}
            >
              {r.toUpperCase()}
            </button>
          ))}
        </div>
        <p style={{ color: "var(--text-dim)", fontSize: "0.78rem", margin: 0 }}>
          {t("local.porJuez", { roles: roles.map((r) => r.toUpperCase()).join(", ") })}
        </p>
      </div>

      {modo === "combate"
        ? <CombateLocal rol={rol} puntos={reglas.combate.puntos_esquina} />
        : <FigurasLocal rol={rol} />}
    </div>
  );
}

export default function LocalPage() {
  return (
    <Suspense fallback={<Cargando />}>
      <LocalContent />
    </Suspense>
  );
}
