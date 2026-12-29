/**
 * Los reglamentos, para pintar las pantallas: qué botones hay, cuántos jueces y
 * cómo se llama cada cosa. Quien aplica las reglas es el servidor.
 *
 * Cada `.json` es copia exacta del de `backend/app/reglamentos`; si dejan de ser
 * iguales, falla una prueba del backend.
 */

import type { Idioma } from "@/lib/i18n";
import hapkidoGha from "./hapkido-gha.json";

type Texto = Record<Idioma, string>;
type Jueces = { minimo: number; maximo: number; defecto: number };

/** El texto en español es también el nombre que viaja al servidor y queda en el acta. */
type Punto = Texto & { pts: number };

/** Lo que usan las pantallas; el paquete trae más. */
export interface Reglamento {
  modalidades: { nombre: string }[];
  cinturones: (Texto & { grupo: string })[];
  rangos_cinturon: { nombre: string; grupos: string[] }[];
  combate: {
    jueces: Jueces;
    duraciones: number[];
    duracion: number;
    /** En la decisiva, el primer punto da el combate. */
    rondas: { id: string; decisiva?: boolean; pantalla: Texto; boton: Texto; reporte: Texto }[];
    puntos_esquina: Punto[];
    puntos_central: Punto[];
    faltas: Record<"kyonggo" | "gamjeum", { nombre: string; resta: number }>;
  };
  figuras: { jueces: Jueces; categorias: string[] };
}

const POR_DEFECTO = "hapkido-gha";

const REGLAMENTOS: Record<string, Reglamento> = { [POR_DEFECTO]: hapkidoGha };

/** El reglamento con ese id; sin id (nadie lo ha dicho todavía), el de siempre. */
export function reglamento(id: string = POR_DEFECTO): Reglamento {
  return REGLAMENTOS[id];
}

/** Los papeles de los `n` primeros jueces de esquina: «j1», «j2»… */
export function idsJueces(n: number): string[] {
  return Array.from({ length: n }, (_, i) => `j${i + 1}`);
}

/** Con cuántos jueces deja puntuar el reglamento, de menos a más. */
export function opcionesJueces({ minimo, maximo }: Jueces): number[] {
  return Array.from({ length: maximo - minimo + 1 }, (_, i) => minimo + i);
}
