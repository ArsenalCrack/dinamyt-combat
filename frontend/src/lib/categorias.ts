export const CATEGORIA_NOMBRE_MAX = 40;

/**
 * Normaliza un nombre de categoría: solo letras y espacios, espacios
 * colapsados y todo en MAYÚSCULAS. Espejo de `_normalizar_nombre_categoria`
 * del backend.
 */
export function normalizarCategoria(raw: string): string {
  return raw
    .replace(/[^\p{L} ]/gu, "")
    .replace(/\s+/g, " ")
    .toUpperCase()
    .slice(0, CATEGORIA_NOMBRE_MAX);
}
