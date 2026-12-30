"use client";

// Varias a elegir a la vez: cada una es un botón que se enciende y se apaga.

export interface Opcion {
  valor: string;
  etiqueta?: string;
  /** No se puede tocar: está encendida o apagada por otra cosa. */
  fija?: boolean;
}

/** La lista con ese valor puesto, o quitado si ya estaba. */
export function alternar(lista: string[], valor: string): string[] {
  return lista.includes(valor) ? lista.filter((x) => x !== valor) : [...lista, valor];
}

export default function Opciones({ titulo, ayuda, opciones, elegidas, onToggle }: {
  titulo: string;
  ayuda?: string;
  opciones: Opcion[];
  elegidas: string[];
  onToggle: (valor: string) => void;
}) {
  return (
    <div role="group" aria-label={titulo}>
      <div className="microetiqueta" style={{ marginBottom: 6 }}>{titulo}</div>
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
        {opciones.map(({ valor, etiqueta = valor, fija }) => {
          const activa = elegidas.includes(valor);
          return (
            <button
              key={valor}
              type="button"
              className="btn btn-sm"
              disabled={fija}
              onClick={() => onToggle(valor)}
              style={{
                background: activa ? "var(--gold-bg)" : undefined,
                borderColor: activa ? "var(--gold-border)" : "var(--border)",
                color: activa ? "var(--gold)" : undefined,
                fontSize: "0.8rem",
              }}
              aria-pressed={activa}
            >
              {activa ? "✓ " : ""}{etiqueta}
            </button>
          );
        })}
      </div>
      {ayuda && (
        <p style={{ color: "var(--text-dim)", fontSize: "0.82rem", margin: "6px 0 0" }}>{ayuda}</p>
      )}
    </div>
  );
}
