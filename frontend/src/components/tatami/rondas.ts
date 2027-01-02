/** El combate por rondas, tal como lo manda `combate_rondas_engine`, y cómo se lee. */

import type { CombateComun } from "@/hooks/useCombate";
import type { Idioma } from "@/lib/i18n";
import { idsJueces, reglamento, type CombatePorRondas } from "@/reglamentos";

export type Lado = "hong" | "chung";
export const LADOS: Lado[] = ["hong", "chung"];
export const RIVAL: Record<Lado, Lado> = { hong: "chung", chung: "hong" };

type Cuentas = Record<Lado, { puntos: number; giro: number; faltas: number }>;
type Motivo = "tiempo" | "diferencia" | "faltas" | "central";
type Por = "puntos" | "giro" | "faltas" | "jueces";

export interface RondasState extends CombateComun {
  /** «cierre»: la ronda está parada, y el Juez Central todavía no la ha cerrado. */
  fase: "ronda" | "cierre" | "descanso";
  /** Hasta que el reloj arranca por primera vez, los toques son de prueba. */
  empezada: boolean;
  /** Por qué se paró, y quién se la lleva así. Sin ganador, lo señalan los jueces. */
  cierre: { motivo: Motivo; ganador: Lado | null; por: Por } | null;
  /** Lo que va en la ronda abierta. */
  cuentas: Cuentas;
  /** Las rondas de cada uno. */
  ganadas: Record<Lado, number>;
  /** Las ya cerradas. */
  rondas: { id: string; ganador: Lado; cuentas: Cuentas }[];
  /** Lo que marcó cada juez. Cuenta (`vale`) cuando coinciden los que hacen falta. */
  toques: {
    id: number;
    ronda: string;
    color: Lado;
    pts: number;
    tiempo: number;
    jueces: Record<string, { juez_asignacion: string }>;
    vale: boolean;
  }[];
  ganadorPor?: string;
}

const SIN_CUENTAS = { puntos: 0, giro: 0, faltas: 0 };

/** El de un aparato que no ha llegado a oír al servidor: lo justo para usar la libreta. */
export function sinServidor(id: string, reglas: CombatePorRondas): RondasState {
  return {
    reglamento: id,
    nombreHong: "Hong",
    nombreChung: "Chung",
    nombresJueces: Object.fromEntries(idsJueces(reglas.jueces.maximo).map((j) => [j, ""])),
    numJueces: reglas.jueces.defecto,
    historial: [],
    log: [],
    segundos: reglas.duracion,
    segundosMax: reglas.duracion,
    activo: false,
    ronda: reglas.rondas[0].id,
    fase: "ronda",
    empezada: false,
    cierre: null,
    cuentas: { hong: SIN_CUENTAS, chung: SIN_CUENTAS },
    ganadas: { hong: 0, chung: 0 },
    rondas: [],
    toques: [],
  };
}

export function nombreDe(state: CombateComun, lado: Lado) {
  return lado === "hong" ? state.nombreHong : state.nombreChung;
}

export function rondaDe(reglas: CombatePorRondas, id: string) {
  return reglas.rondas.find((r) => r.id === id)!;
}

/** Cuántos jueces tienen que marcar lo mismo para que cuente. */
export function necesarios(state: RondasState, reglas: CombatePorRondas) {
  return Math.min(reglas.coinciden.jueces, state.numJueces);
}

/** Cómo se ganó, en el idioma de quien mira: el servidor lo escribe en español. */
export function decisionDe(state: CombateComun, idioma: Idioma): string | undefined {
  const { combate } = reglamento(state.reglamento);
  if (!("sistema" in combate)) return undefined;
  return combate.decisiones.find((d) => d.id === (state as RondasState).ganadorPor)?.[idioma];
}
