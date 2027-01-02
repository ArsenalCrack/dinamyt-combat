"""
Motor de secciones (categorización automática de competidores).

Portado del paquete @dinamyt/campeonatos-core (categorizacion.ts + secciones.ts)
del proyecto DINAMYT turbo. Lógica pura, sin IO ni BD, para poder testearla en
aislamiento.

El admin configura, por modalidad, listas de categorías de cinturón, edad y
peso, y el género. De ahí se arma el árbol
    Modalidad → Género → Cinturón → Edad → Peso
cuyas HOJAS son las secciones. Un nivel sin categorías se omite; el peso vacío
produce una única sección sin división por peso.

Cinturón: el admin define, por categoría, QUÉ GRUPOS de cinturón entran (ej.
una categoría "Principiantes" = [BLANCO, PRINCIPIANTE]). El competidor cae en
la sección cuya categoría de cinturón incluye su grupo (ver
`emparejar_seccion`).
"""

import re
from datetime import date
from math import inf, nextafter

from .. import reglamentos


def config_categorias_default(reglamento=None):
    """
    Config inicial editable por el admin: las modalidades, los cinturones y las
    edades de partida de ese reglamento (su id). En combate, con sus pesos si los
    trae; si no, sin división de peso (el admin agrega los cortes de su torneo).

    `tipo_llave` decide qué clase de llave se genera: "combate" (eliminación
    directa) o "figuras" (grupo puntuado).
    """
    reg = reglamentos.cargar(reglamento)
    return {"modalidades": [
        {
            "nombre": m["nombre"],
            "tipo_llave": m["tipo_llave"],
            "activa": True,
            "categorias": {
                "genero": m["genero"],
                "cinturon": [
                    {"activa": True, "valor": r["nombre"], "grupos": list(r["grupos"])}
                    for r in reg["rangos_cinturon"] if r.get("de_partida")
                ],
                "edad": [
                    {"activa": True, "tipo": "individual", "valor": e} for e in reg["edades"]
                ],
                "peso": [],
                **({"pesos_oficiales": True}
                   if reg.get("pesos") and m["tipo_llave"] == "combate" else {}),
            },
        }
        for m in reg["modalidades"]
    ]}


def modalidades_activas(config, reglamento=None):
    """Los nombres de las que se disputan; sin config guardada, las de partida."""
    config = config or config_categorias_default(reglamento)
    return [m["nombre"] for m in config.get("modalidades") or [] if m.get("activa", True)]


def calcular_edad(fecha_nacimiento, ref=None, del_anio=False):
    """
    Edad (años) a una fecha de referencia, la del campeonato: la cumplida ese día
    o, con `del_anio`, la que cumple ese año.
    """
    if fecha_nacimiento is None:
        return None
    ref = ref or date.today()
    edad = ref.year - fecha_nacimiento.year
    if not del_anio and (ref.month, ref.day) < (fecha_nacimiento.month, fecha_nacimiento.day):
        edad -= 1
    return edad


def _limites(etiqueta):
    """
    (desde, hasta) de una etiqueta de rango, o None si no se entiende.
    Formatos: "-50" (≤50), "50-60" (50..60 inclusive), "70+" (≥70), "+70" (>70) y
    "18" (justo 18). Ignora sufijos como "kg".
    """
    s = re.sub(r"[^0-9.+-]", "", str(etiqueta))
    try:
        if s.endswith("+"):
            return float(s[:-1]), inf
        if s.startswith("+"):
            return nextafter(float(s[1:]), inf), inf
        if s.startswith("-"):
            return -inf, float(s[1:])
        partes = s.split("-")
        desde = float(partes[0])
        return desde, float(partes[1]) if partes[1:] and partes[1] else desde
    except ValueError:
        return None


def en_rango(valor, etiqueta):
    """¿Un valor cae dentro de una etiqueta de rango? (formatos, en `_limites`)"""
    limites = _limites(etiqueta)
    return limites is not None and limites[0] <= valor <= limites[1]


def _dentro(etiqueta, otra):
    """¿Todo lo que abarca una etiqueta de rango cabe en la otra?"""
    una, otra = _limites(etiqueta), _limites(otra)
    return bool(una and otra) and otra[0] <= una[0] and una[1] <= otra[1]


def _expandir(lista):
    """Expande categorías de edad/peso a etiquetas ("valor" o "desde-hasta")."""
    out = []
    for c in lista or []:
        if not c.get("activa", True):
            continue
        if c.get("tipo") == "individual" and c.get("valor"):
            out.append(str(c["valor"]))
        elif c.get("tipo") == "rango":
            out.append(f"{c.get('desde', '')}-{c.get('hasta', '')}")
    return out


def _expandir_cinturon(lista):
    """Expande categorías de cinturón conservando los grupos que abarca cada una."""
    activas = [c for c in (lista or []) if c.get("activa", True)]
    if not activas:
        return [{"label": None, "grupos": []}]
    out = []
    for c in activas:
        grupos = c.get("grupos") or ([c["valor"]] if c.get("valor") else [])
        label = c.get("valor") or ("-".join(grupos) if grupos else None)
        out.append({"label": label, "grupos": grupos})
    return out


def _pesos_de(categorias, genero, edad, oficiales):
    """
    Los cortes de peso de ese género y esa edad. Con `pesos_oficiales`, los del
    reglamento; donde no dice nada (otra edad, o mixto), los que escribió el admin.
    """
    if categorias.get("pesos_oficiales"):
        for tabla in oficiales or []:
            if _dentro(edad, tabla["edad"]) and tabla.get(genero.lower()):
                return tabla[genero.lower()]
    return _expandir(categorias.get("peso")) or [None]


def _clave_seccion(modalidad, genero, cinturon, edad, peso):
    """Clave canónica única de una sección (para deduplicar y regenerar)."""
    partes = [
        modalidad,
        genero,
        cinturon or "",
        f"edad({edad or ''})",
        f"peso({peso or 'SIN_PESO'})",
    ]
    return "-".join(partes).upper().replace(" ", "_")


def nombre_seccion(s):
    """Nombre/descripción legible de la sección (pantallas y reportes)."""
    partes = [s["modalidad"], s["genero"]]
    if s.get("cinturon"):
        partes.append(str(s["cinturon"]))
    if s.get("edad"):
        partes.append(f"{s['edad']} años")
    if s.get("peso"):
        peso = str(s["peso"])
        partes.append(peso if "kg" in peso.lower() else f"{peso} kg")
    return " · ".join(str(p) for p in partes)


def generar_secciones(modalidades, pesos_oficiales=None):
    """
    Genera las secciones (hojas del árbol) desde la config de modalidades.
    `pesos_oficiales`: los `pesos` del reglamento, si los trae.

    `modalidades`: [{
        "nombre": "COMBATE", "tipo_llave": "combate", "activa": True,
        "categorias": {
            "genero": "mixto" | "separado",
            "cinturon": [{"activa", "valor"?, "grupos"?: [..]}],
            "edad":     [{"activa", "tipo": "individual"|"rango", ...}],
            "peso":     [{"activa", "tipo": ..., ...}],
            "pesos_oficiales"?: bool,
        },
    }, ...]
    """
    secciones = []
    for m in modalidades or []:
        if not m.get("activa", True):
            continue
        cat = m.get("categorias") or {}
        genero_cfg = str(cat.get("genero", "mixto")).lower()
        generos = ["Mixto"] if genero_cfg == "mixto" else ["Masculino", "Femenino"]

        cinturones = _expandir_cinturon(cat.get("cinturon"))
        edades = _expandir(cat.get("edad")) or [None]

        for g in generos:
            for c in cinturones:
                for e in edades:
                    for p in _pesos_de(cat, g, e, pesos_oficiales):
                        seccion = {
                            "clave": _clave_seccion(m["nombre"], g, c["label"], e, p),
                            "modalidad": m["nombre"],
                            "tipo_llave": m.get("tipo_llave") or "combate",
                            "genero": g,
                            "cinturon": c["label"],
                            "cinturon_grupos": c["grupos"] or None,
                            "edad": e,
                            "peso": p,
                        }
                        seccion["nombre"] = nombre_seccion(seccion)
                        secciones.append(seccion)
    return secciones


def emparejar_seccion(secciones, criterio):
    """
    Encuentra la sección que corresponde a un competidor: misma modalidad;
    género igual o sección Mixto; el grupo de cinturón del competidor incluido
    en los grupos de la sección; y edad/peso dentro de los rangos.

    `criterio`: {"modalidad", "genero", "grupo_cinturon", "edad", "peso"}
    Retorna la sección o None. Si la sección exige edad/peso y el competidor
    no tiene el dato, no empareja (el llamador reporta el aviso).
    """
    genero = str(criterio.get("genero") or "").upper()
    grupo = str(criterio.get("grupo_cinturon") or "").upper()
    edad = criterio.get("edad")
    peso = criterio.get("peso")

    for s in secciones:
        if s["modalidad"] != criterio.get("modalidad"):
            continue
        sg = str(s["genero"]).upper()
        if sg != "MIXTO" and sg != genero:
            continue
        grupos = s.get("cinturon_grupos") or []
        if grupos and grupo not in [str(x).upper() for x in grupos]:
            continue
        if s.get("edad"):
            if edad is None or not en_rango(edad, s["edad"]):
                continue
        if s.get("peso"):
            if peso is None or not en_rango(peso, s["peso"]):
                continue
        return s
    return None
