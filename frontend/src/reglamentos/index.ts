/**
 * Los reglamentos, para pintar las pantallas: qué botones hay, cuántos jueces y
 * cómo se llama cada cosa. Quien aplica las reglas es el servidor.
 *
 * Cada `.json` es copia exacta del de `backend/app/reglamentos`; si dejan de ser
 * iguales, falla una prueba del backend.
 */

import type { Idioma } from "@/lib/i18n";
import hapkidoGha from "./hapkido-gha.json";
import taekwondoWt from "./taekwondo-wt.json";

type Texto = Record<Idioma, string>;
type Jueces = { minimo: number; maximo: number; defecto: number };

/** El texto en español es también el nombre que viaja al servidor y queda en el acta. */
type Punto = Texto & { pts: number };

interface Combate {
  jueces: Jueces;
  duraciones: number[];
  duracion: number;
  /** En la decisiva, el primer punto da el combate. */
  rondas: { id: string; decisiva?: boolean; pantalla: Texto; boton: Texto; reporte: Texto }[];
  puntos_esquina: Punto[];
  /** Lo que se dice al proclamar al ganador. */
  voz_ganador: string;
}

/** Gana quien suma más, con lo que también da el Juez Central. */
export interface CombatePorPuntos extends Combate {
  puntos_central: Punto[];
  faltas: Record<"kyonggo" | "gamjeum", { nombre: string; resta: number }>;
}

/** Gana quien se lleva `gana_con` rondas, y un punto es de varios jueces. */
export interface CombatePorRondas extends Combate {
  sistema: string;
  coinciden: { jueces: number; margen_ms: number };
  gana_con: number;
  faltas: {
    gamjeum: {
      nombre: string; al_rival: number; al_rival_final: number; final_segundos: number; maximo: number;
    };
  };
  superioridad: number;
  decisiones: (Texto & { id: string; por_rondas?: boolean; descalifica?: boolean })[];
}

/** Lo que usan las pantallas; el paquete trae más. */
export interface Reglamento {
  id: string;
  /** De qué arte marcial es; los ids, en `lib/artes.ts`. */
  arte: string;
  nombre: string;
  modalidades: { nombre: string }[];
  /** Cuenta la edad que se cumple ese año, y no la de ese día. */
  edad_del_anio?: boolean;
  /** Los cortes de peso oficiales, por edad y género. */
  pesos?: { edad: string; masculino: string[]; femenino: string[] }[];
  cinturones: (Texto & { grupo: string })[];
  rangos_cinturon: { nombre: string; grupos: string[] }[];
  combate: CombatePorPuntos | CombatePorRondas;
  /** Sin ella no hay modalidades puntuadas. */
  figuras?: { jueces: Jueces; categorias: string[] };
}

const POR_DEFECTO = "hapkido-gha";

const REGLAMENTOS: Record<string, Reglamento> = {
  [POR_DEFECTO]: hapkidoGha,
  "taekwondo-wt": taekwondoWt,
};

/** El reglamento con ese id; sin id (nadie lo ha dicho todavía), el de siempre. */
export function reglamento(id: string = POR_DEFECTO): Reglamento {
  return REGLAMENTOS[id];
}

/** Los que hay para elegir al crear un campeonato. */
export const TODOS = Object.values(REGLAMENTOS);

const RECORDADO = "dinamyt_reglamento";

/** Apunta en este aparato con qué reglamento se puntúa, para cuando no haya servidor que lo diga. */
export function recordar(id: string, tatamiId?: string) {
  try {
    localStorage.setItem(RECORDADO, id);
    if (tatamiId) localStorage.setItem(`${RECORDADO}_${tatamiId}`, id);
  } catch { /* sin almacenamiento, sin recuerdo */ }
}

/** El último de ese tatami; sin decir cuál, el último de este aparato. */
export function recordado(tatamiId?: string): Reglamento {
  let id: string | null = null;
  try {
    id = localStorage.getItem(tatamiId ? `${RECORDADO}_${tatamiId}` : RECORDADO);
  } catch { /* en el servidor, o sin almacenamiento */ }
  return REGLAMENTOS[id ?? POR_DEFECTO] ?? REGLAMENTOS[POR_DEFECTO];
}

/** El reglamento del que salen los cinturones de un arte, si hay alguno. */
export function reglamentoDeArte(arte: string): Reglamento | undefined {
  return TODOS.find((r) => r.arte === arte);
}

/** Los grupos en los que se compite, en el orden de los cinturones. */
export function gruposDe(r: Reglamento): string[] {
  return [...new Set(r.cinturones.map((c) => c.grupo))];
}

/** Los papeles de los `n` primeros jueces de esquina: «j1», «j2»… */
export function idsJueces(n: number): string[] {
  return Array.from({ length: n }, (_, i) => `j${i + 1}`);
}

/** Con cuántos jueces deja puntuar el reglamento, de menos a más. */
export function opcionesJueces({ minimo, maximo }: Jueces): number[] {
  return Array.from({ length: maximo - minimo + 1 }, (_, i) => minimo + i);
}
