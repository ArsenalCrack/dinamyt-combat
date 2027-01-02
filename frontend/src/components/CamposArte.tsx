"use client";

// Con qué compite alguien: su cinturón y, si el campeonato acepta varias artes, de
// cuál viene. A quien es del arte del reglamento el grupo le sale del cinturón; a
// quien viene de otra hay que elegírselo.

import {
  ARTES,
  OPEN,
  SIN_CAMPEONATO,
  aceptaVarias,
  cinturonEn,
  nombreArte,
  type Cinturones,
  type ConQueCompite,
  type ReglasDeInscripcion,
} from "@/lib/artes";
import { useI18n } from "@/lib/i18n";
import { enMayusculas } from "@/lib/texto";
import { gruposDe, reglamento, reglamentoDeArte } from "@/reglamentos";

/** La que se escribe a mano, mientras no se diga cuál. En mayúsculas, como se guardan. */
const OTRA = "OTRA";

const legible = (grupo: string) => grupo.charAt(0) + grupo.slice(1).toLowerCase();

export default function CamposArte<T extends ConQueCompite>({ value, onChange, reglas, ficha }: {
  value: T;
  onChange: (next: T) => void;
  /** Sin campeonato, el cinturón es para la ficha, y no se pregunta en qué grupo compite. */
  reglas?: ReglasDeInscripcion | null;
  /** Su ficha, si ya tiene: al cambiar de arte se pone el cinturón que tenga en ella. */
  ficha?: Cinturones | null;
}) {
  const { t } = useI18n();
  const { reglamento: id, artes } = reglas ?? SIN_CAMPEONATO;
  const suyo = reglamento(id);
  const deOtraArte = value.arte !== "";
  const eligeGrupo = deOtraArte && Boolean(reglas);
  const escrita = artes === OPEN && deOtraArte && !ARTES.includes(value.arte);

  // La que ya tiene sigue en la lista aunque el campeonato haya dejado de aceptarla.
  const otras = new Set((artes === OPEN ? ARTES : artes).filter((a) => a !== suyo.arte));
  if (deOtraArte && !escrita) otras.add(value.arte);

  // Sin una lista de cinturones de su arte, el suyo se escribe.
  const cinturones = (deOtraArte ? reglamentoDeArte(value.arte) : suyo)?.cinturones;
  const elSuyo = cinturones?.find((c) => c.es.toLowerCase() === value.cinturon.toLowerCase());
  const grupo = eligeGrupo ? undefined : elSuyo?.grupo;

  return (
    <>
      {aceptaVarias(artes) && (
        <label className="comp-field">
          <span className="comp-label">{t("form.arte")}</span>
          <select
            className="input"
            value={escrita ? OTRA : value.arte}
            onChange={(e) => {
              const arte = e.target.value;
              onChange({
                ...value, arte, grupo_cinturon: "",
                cinturon: ficha ? cinturonEn(ficha, arte || suyo.arte) : "",
              });
            }}
          >
            <option value="">{nombreArte(suyo.arte)}</option>
            {[...otras].map((a) => <option key={a} value={a}>{nombreArte(a)}</option>)}
            {artes === OPEN && <option value={OTRA}>{t("form.arteOtra")}</option>}
          </select>
          {escrita && (
            <input
              className="input"
              value={value.arte === OTRA ? "" : value.arte}
              onChange={(e) => onChange({ ...value, arte: enMayusculas(e.target.value).trimStart() || OTRA })}
              placeholder={t("form.arteOtraPh")}
              aria-label={t("form.arteOtraPh")}
              maxLength={60}
              required
            />
          )}
        </label>
      )}
      <label className="comp-field">
        <span className="comp-label">
          {t("form.cinturon")}{" "}
          {grupo ? (
            <span className="comp-hint" style={{ color: "var(--gold)" }}>
              {t("form.grupoFlecha", { grupo: legible(grupo) })}
            </span>
          ) : !eligeGrupo && (
            <span className="comp-hint">{t("form.grupoAuto")}</span>
          )}
        </span>
        {cinturones ? (
          <select
            className="input"
            value={value.cinturon}
            onChange={(e) => onChange({ ...value, cinturon: e.target.value })}
          >
            <option value="">{t("form.sinDefinir")}</option>
            {/* Escrito a mano, de cuando su arte no tenía lista: se ve, y al guardar hay que cambiarlo. */}
            {value.cinturon && !elSuyo && <option value={value.cinturon}>{value.cinturon}</option>}
            {cinturones.map((c) => (
              <option key={c.es} value={c.es}>{c.es}</option>
            ))}
          </select>
        ) : (
          <input
            className="input"
            value={value.cinturon}
            onChange={(e) => onChange({ ...value, cinturon: e.target.value })}
            placeholder={t("form.cinturonPh")}
            maxLength={50}
          />
        )}
      </label>
      {eligeGrupo && (
        <label className="comp-field">
          <span className="comp-label">
            {t("form.grupo")} <span className="comp-hint">{t("form.grupoElige")}</span>
          </span>
          <select
            className="input"
            value={value.grupo_cinturon}
            onChange={(e) => onChange({ ...value, grupo_cinturon: e.target.value })}
            required
          >
            <option value="">{t("geo.selecciona")}</option>
            {gruposDe(suyo).map((g) => <option key={g} value={g}>{legible(g)}</option>)}
          </select>
        </label>
      )}
    </>
  );
}
