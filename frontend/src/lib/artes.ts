/**
 * Las artes marciales de un campeonato, y con cuál compite cada persona.
 *
 * Se compite con un solo reglamento. A quien es de su arte el grupo le sale del
 * cinturón; a quien viene de otra se lo elige quien inscribe. Las reglas las aplica
 * el servidor (`backend/app/artes.py`); una prueba suya compara la lista.
 */

import type { CompetidorData, InscripcionData } from "@/lib/api";
import { reglamento, TODOS } from "@/reglamentos";

export const ARTES = ["hapkido", "taekwondo", "kickboxing", "karate", "judo"];

/** En vez de una lista: el campeonato acepta cualquier arte. */
export const OPEN = "open";

export type ArtesQueAcepta = string[] | typeof OPEN;

/** Lo que hay que saber de un campeonato para inscribir en él. */
export interface ReglasDeInscripcion {
  reglamento: string;
  /** La del reglamento está siempre, y va delante. */
  artes: ArtesQueAcepta;
}

/** `arte` vacía es la del reglamento, y entonces `grupo_cinturon` no se elige. */
export interface ConQueCompite {
  arte: string;
  cinturon: string;
  grupo_cinturon: string;
}

export type Cinturones = Pick<
  CompetidorData, "cinturon" | "grupo_cinturon" | "otros_cinturones"
>;

/** De qué arte es el `cinturon` de la ficha: de cuando solo había una. */
const ARTE_DE_LA_FICHA = "hapkido";

/** La ficha suelta, sin campeonato: un cinturón de cualquier arte que tenga lista. */
export const SIN_CAMPEONATO: ReglasDeInscripcion = {
  reglamento: reglamento().id,
  artes: TODOS.map((r) => r.arte),
};

/** Cómo se escribe: las conocidas se llaman igual en español y en inglés. */
export function nombreArte(arte: string): string {
  return ARTES.includes(arte) ? arte[0].toUpperCase() + arte.slice(1) : arte;
}

/** Con una sola, el arte no se pregunta ni se nombra en ninguna pantalla. */
export function aceptaVarias(artes: ArtesQueAcepta): boolean {
  return artes === OPEN || artes.length > 1;
}

/** Si al inscribir hay que decir con qué compite: no basta con el cinturón de la ficha. */
export function pideCinturon({ reglamento: id, artes }: ReglasDeInscripcion): boolean {
  return aceptaVarias(artes) || reglamento(id).arte !== ARTE_DE_LA_FICHA;
}

/** Las que acepta, para enseñarlas; `cualquiera` es cómo se dice open. */
export function textoDeArtes(artes: ArtesQueAcepta, cualquiera: string): string {
  return artes === OPEN ? cualquiera : artes.map(nombreArte).join(", ");
}

/** El cinturón que tiene en un arte; vacío si no tiene. */
export function cinturonEn(ficha: Cinturones, arte: string): string {
  return (arte === ARTE_DE_LA_FICHA ? ficha.cinturon : ficha.otros_cinturones[arte]) || "";
}

/** El grupo que le da su cinturón en un reglamento; vacío si no tiene de esa arte. */
export function grupoEn(ficha: Cinturones, idReglamento: string): string {
  const { arte, cinturones } = reglamento(idReglamento);
  if (arte === ARTE_DE_LA_FICHA) return ficha.grupo_cinturon || "";
  return cinturones.find((c) => c.es === cinturonEn(ficha, arte))?.grupo ?? "";
}

/** Los cinturones de una ficha, para enseñarlos. */
export function cinturonesDe(ficha: Cinturones): string[] {
  const otros = Object.entries(ficha.otros_cinturones);
  if (!otros.length) return ficha.cinturon ? [ficha.cinturon] : [];
  return [[ARTE_DE_LA_FICHA, ficha.cinturon], ...otros]
    .filter(([, cinturon]) => cinturon)
    .map(([arte, cinturon]) => `${nombreArte(arte as string)}: ${cinturon}`);
}

/**
 * Con qué se propone inscribir a quien ya tiene ficha: con el arte del reglamento o,
 * si no tiene cinturón en ella, con la primera de las que se aceptan en que sí tenga.
 */
export function deEntrada(ficha: Cinturones, { reglamento: id, artes }: ReglasDeInscripcion): ConQueCompite {
  const propia = reglamento(id).arte;
  const suya = [propia, ARTE_DE_LA_FICHA, ...Object.keys(ficha.otros_cinturones)].find(
    (arte) => cinturonEn(ficha, arte) && (artes === OPEN || artes.includes(arte))
  ) ?? propia;
  return { arte: suya === propia ? "" : suya, cinturon: cinturonEn(ficha, suya), grupo_cinturon: "" };
}

/** Con qué está inscrito. */
export function conQueEsta(ins: InscripcionData): ConQueCompite {
  return {
    arte: ins.arte ?? "",
    cinturon: ins.cinturon ?? "",
    grupo_cinturon: (ins.arte && ins.grupo_cinturon_efectivo) || "",
  };
}
