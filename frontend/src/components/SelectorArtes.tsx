"use client";

// Las artes que acepta un campeonato: la de su reglamento siempre, y las demás o
// cualquiera (open) si quien organiza las marca.

import Opciones, { alternar } from "@/components/Opciones";
import { ARTES, OPEN, nombreArte, type ArtesQueAcepta } from "@/lib/artes";
import { useI18n } from "@/lib/i18n";

export default function SelectorArtes({ propia, value, onChange }: {
  /** La del reglamento. */
  propia: string;
  value: ArtesQueAcepta;
  onChange: (artes: ArtesQueAcepta) => void;
}) {
  const { t } = useI18n();
  const open = value === OPEN;
  const lista = value === OPEN ? [] : value;

  return (
    <Opciones
      titulo={t("camp.campos.artes")}
      ayuda={t("camp.campos.artesAyuda")}
      opciones={[
        ...[propia, ...ARTES.filter((a) => a !== propia)].map((a) => ({
          valor: a, etiqueta: nombreArte(a), fija: open || a === propia,
        })),
        { valor: OPEN, etiqueta: t("camp.artes.open") },
      ]}
      elegidas={open ? [propia, ...ARTES, OPEN] : [propia, ...lista]}
      onToggle={(a) => onChange(a === OPEN ? (open ? [] : OPEN) : alternar(lista, a))}
    />
  );
}
