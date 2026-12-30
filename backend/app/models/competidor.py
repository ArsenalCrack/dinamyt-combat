"""
Modelos: Competidor e Inscripcion

- Competidor: atleta registrado en el sistema (independiente del campeonato).
  Guarda las características que permiten categorizarlo automáticamente:
  fecha de nacimiento, género, grupo de cinturón y peso.
- Inscripcion: vínculo competidor ↔ campeonato. Congela un snapshot del peso
  y el cinturón al momento de inscribir (el historial no cambia si el atleta
  sube de cinturón después) y lista las modalidades en las que participa.
"""

import re
import unicodedata
from datetime import datetime, timezone
from .. import reglamentos
from ..extensions import db
from ..timeutil import iso_utc
from ..uid import nuevo_uid

GENEROS = ("MASCULINO", "FEMENINO")

# Estado de una inscripción:
# - aceptada: participa (la crea el admin directo, o el admin aprueba la de un maestro).
# - pendiente: solicitud de un maestro por revisar (no cuenta ni entra a llaves).
# - rechazada: solicitud denegada por el admin (guarda motivo_rechazo).
ESTADOS_INSCRIPCION = ("aceptada", "pendiente", "rechazada")

# De qué arte es `competidores.cinturon`: de cuando solo había una.
ARTE_DE_LA_FICHA = reglamentos.cargar()["arte"]


def _clave_cinturon(nombre):
    """Normaliza para comparar: sin acentos, minúsculas, separadores unificados
    (espacio, guion y barra cuentan igual: "marron negro" == "Marrón/Negro")."""
    plano = "".join(
        c for c in unicodedata.normalize("NFD", str(nombre or ""))
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[\s\-/]+", "/", plano.strip().lower())


def cinturones_localizados(lang="es", reglamento=None):
    """Nombres de cinturón para la plantilla, en el idioma pedido."""
    return [c["en" if lang == "en" else "es"] for c in reglamentos.cargar(reglamento)["cinturones"]]


def normalizar_cinturon(nombre, reglamento=None):
    """
    Devuelve (nombre_canonico, grupo) si el cinturón está en la lista de ese
    reglamento (su id), o (None, None) si no se reconoce. El admin elige el
    cinturón; el grupo se deriva SOLO.

    Acepta variantes de mayúsculas, acentos y separadores ("marron negro",
    "Naranja-Verde"...) y los nombres en inglés (White, Yellow, Brown/Black...),
    pero el que se guarda es siempre el español.
    """
    clave = _clave_cinturon(nombre)
    for c in reglamentos.cargar(reglamento)["cinturones"]:
        if clave in (_clave_cinturon(c["es"]), _clave_cinturon(c["en"])):
            return c["es"], c["grupo"]
    return None, None


class Competidor(db.Model):
    __tablename__ = "competidores"
    __table_args__ = (
        # El documento es único DENTRO DE CADA WORKSPACE, no en todo el sistema.
        # Ver el comentario de `documento` y `_documento_unico_por_workspace`
        # en schema_compat.py, que cambia las bases que ya existían.
        db.Index(
            "uq_competidores_workspace_documento", "created_by", "documento", unique=True
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    # Identidad estable entre instancias (local ↔ online). Ver app/uid.py.
    uid = db.Column(db.String(32), nullable=True, index=True, default=nuevo_uid)
    nombre_completo = db.Column(db.String(200), nullable=False)
    # Documento de identidad: identificador natural para no duplicar atletas
    # (puede faltar en registros rápidos).
    #
    # ── Único por WORKSPACE, no en todo el sistema (24 sep 2026) ──
    #
    # Fue único en toda la base, y eso chocaba con que la ficha es DEL
    # workspace que la inscribió (F3: «una persona puede tener una ficha en
    # cada workspace, y las dos son suyas»). Dos síntomas:
    #
    #   · En PostgreSQL, un admin que daba de alta a alguien que ya tenía ficha
    #     en OTRO workspace recibía un 500: RLS le escondía la ficha ajena, la
    #     comprobación de duplicado no la veía, y el INSERT chocaba.
    #   · Con F5, el maestro invitado a campeonatos de dos federaciones no podía
    #     inscribir a la misma alumna en la segunda.
    #
    # Dentro de un workspace sigue sin poder repetirse (`__table_args__`).
    documento = db.Column(db.String(30), nullable=True, index=True)
    fecha_nacimiento = db.Column(db.Date, nullable=True)
    genero = db.Column(db.String(20), nullable=True)  # MASCULINO | FEMENINO
    # Grupo para categorizar (BLANCO..NEGRO): se DERIVA del cinturón elegido
    # (catálogo del reglamento), no se escribe a mano.
    grupo_cinturon = db.Column(db.String(20), nullable=True)
    cinturon = db.Column(db.String(50), nullable=True)
    # Los que tiene en otras artes: {"taekwondo": "Azul"}. Aparte, porque un azul
    # de taekwondo no es uno de hapkido y no dice en qué grupo compite.
    otros_cinturones = db.Column(db.JSON, nullable=True)
    peso = db.Column(db.Float, nullable=True)  # kg
    club = db.Column(db.String(200), nullable=True)
    # ── De quién es esta ficha (F3 de PLAN-CAMPEONATOS, parte 3) ────────────
    #
    # El `sub` de la cuenta de DINAMYT de la persona que compite con esta
    # ficha. Es lo que convierte «ANA GÓMEZ» en «tú»: `/api/mi/*` solo enseña
    # lo que cuelga de las fichas con TU `sub`.
    #
    # Nullable, y así seguirá en la mayoría: la ficha existe ANTES que la
    # cuenta (D5). El atleta independiente compite sin DINAMYT, y el día que se
    # la crea reclama su ficha por documento y fecha de nacimiento.
    #
    # El `sub` y no `usuarios.id`, que era la otra mitad de lo que pedía el
    # plan: el id de la fila cambia entre la instalación de internet y la del
    # evento, y el `sub` es el mismo en las dos. Con él viaja en el paquete sin
    # traducir nada (F6-c).
    #
    # Texto también en PostgreSQL, a diferencia de `usuarios.eco_sub`: allí la
    # columna ya existía como `uuid` cuando llegó el código; esta nace aquí.
    # Nunca se hace JOIN entre las dos —se compara con el texto del pase—, así
    # que no hay tipos que casar. Sin `unique`: dos fichas de la misma persona
    # (una por workspace) pueden ser tuyas a la vez.
    eco_sub = db.Column(db.String(64), nullable=True, index=True)
    # Categoría Especial: en figuras recibe siempre el 1er puesto sin afectar
    # el ranking normal (el motor de figuras ya lo maneja).
    categoria_especial = db.Column(db.Boolean, default=False, nullable=True)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=True)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    # Última actualización de datos del atleta (peso, cinturón...). Al inscribir
    # a un nuevo campeonato, si esta fecha es vieja (> ventana de días) se pide
    # al admin confirmar o actualizar los datos. NULL en filas creadas antes de
    # esta columna: se usa created_at como referencia.
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=True,
    )

    inscripciones = db.relationship(
        "Inscripcion", backref="competidor", lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def cinturon_en(self, arte):
        """Su cinturón en esa arte, o None."""
        if arte == ARTE_DE_LA_FICHA:
            return self.cinturon
        return (self.otros_cinturones or {}).get(arte)

    def poner_cinturon(self, arte, nombre):
        """Le pone (o le quita, con None) el cinturón de esa arte."""
        if arte == ARTE_DE_LA_FICHA:
            self.cinturon = nombre
            self.grupo_cinturon = normalizar_cinturon(nombre)[1]
            return
        otros = {**(self.otros_cinturones or {}), arte: nombre}
        self.otros_cinturones = {a: c for a, c in otros.items() if c} or None

    def grupo_en(self, id_reglamento):
        """El grupo que le da su cinturón en ese reglamento, o None."""
        reglamento = reglamentos.cargar(id_reglamento)
        if reglamento["id"] == reglamentos.POR_DEFECTO:
            return self.grupo_cinturon
        return normalizar_cinturon(self.cinturon_en(reglamento["arte"]), id_reglamento)[1]

    def to_dict(self, num_inscripciones=None):
        data = {
            "id": self.id,
            "nombre_completo": self.nombre_completo,
            "documento": self.documento,
            "fecha_nacimiento": (
                self.fecha_nacimiento.isoformat() if self.fecha_nacimiento else None
            ),
            "genero": self.genero,
            "grupo_cinturon": self.grupo_cinturon,
            "cinturon": self.cinturon,
            "otros_cinturones": self.otros_cinturones or {},
            "peso": self.peso,
            "club": self.club,
            "categoria_especial": bool(self.categoria_especial),
            # Solo SI está enlazada, nunca a qué cuenta: el `sub` no le sirve de
            # nada a quien administra, y es lo único que abre el panel ajeno.
            "cuenta_enlazada": bool(self.eco_sub),
            "activo": self.activo,
            "created_at": iso_utc(self.created_at),
            # Filas viejas sin updated_at: la última actualización conocida
            # es su fecha de creación.
            "updated_at": iso_utc(self.updated_at or self.created_at),
        }
        if num_inscripciones is not None:
            data["num_inscripciones"] = num_inscripciones
        return data

    def __repr__(self):
        return f"<Competidor {self.nombre_completo}>"


def _origen_del_alumno(maestro, competidor):
    """{club, delegacion, pais_delegacion} del dojang del que viene el alumno.

    Un maestro puede dirigir varios dojangs, y cada uno está donde está: el
    admin que revisa la solicitud necesita ver la delegación DE ESE club, no la
    del principal. Si el club del alumno no cuadra con ninguno (datos viejos,
    o el admin le quitó ese dojang), se cae a los del maestro, que es lo que se
    enseñaba antes.
    """
    club = getattr(competidor, "club", None)
    ficha = maestro.club_por_nombre(club) if club else None
    if ficha is None:
        return {
            "club": maestro.club,
            "delegacion": maestro.delegacion,
            "pais_delegacion": maestro.pais_delegacion,
        }
    return {
        "club": ficha["nombre"],
        "delegacion": ficha["ciudad"],
        "pais_delegacion": ficha["pais"],
    }


class Inscripcion(db.Model):
    __tablename__ = "inscripciones"
    __table_args__ = (
        db.UniqueConstraint(
            "campeonato_id", "competidor_id", name="uq_inscripcion_camp_comp"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    # Identidad estable entre instancias (local ↔ online). Ver app/uid.py.
    uid = db.Column(db.String(32), nullable=True, index=True, default=nuevo_uid)
    campeonato_id = db.Column(
        db.Integer, db.ForeignKey("campeonatos.id"), nullable=False, index=True
    )
    competidor_id = db.Column(
        db.Integer, db.ForeignKey("competidores.id"), nullable=False, index=True
    )
    # Con qué arte compite, si no es la del reglamento (NULL). Entonces el grupo
    # no sale de su cinturón: lo eligió quien lo inscribió (app/artes.py).
    arte = db.Column(db.String(60), nullable=True)
    # Modalidades en las que participa (lista de nombres, ej. ["COMBATE"]).
    modalidades = db.Column(db.JSON, nullable=True)
    # Snapshots al inscribir: si son NULL se usa el dato actual del competidor.
    peso = db.Column(db.Float, nullable=True)
    grupo_cinturon = db.Column(db.String(20), nullable=True)
    # Moderación: las del admin nacen "aceptada"; las de un maestro "pendiente"
    # hasta que el admin las acepte/rechace (ver ESTADOS_INSCRIPCION).
    estado = db.Column(db.String(20), default="aceptada", nullable=False)
    # Quién envió la inscripción (admin o maestro). Para el audit "solicitado por".
    created_by = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=True)
    motivo_rechazo = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    autor = db.relationship("Usuario", foreign_keys=[created_by])

    @property
    def peso_efectivo(self):
        """Peso para categorizar: el de la inscripción o, si falta, el actual."""
        if self.peso is not None:
            return self.peso
        return self.competidor.peso if self.competidor else None

    @property
    def grupo_cinturon_efectivo(self):
        """Grupo de cinturón para categorizar (snapshot o el actual)."""
        if self.grupo_cinturon:
            return self.grupo_cinturon
        if self.arte or not self.competidor:
            return None  # de otra arte no hay de dónde sacarlo
        return self.competidor.grupo_en(self.campeonato.reglamento if self.campeonato else None)

    @property
    def cinturon(self):
        """El cinturón de su ficha en el arte con el que compite."""
        if not self.competidor:
            return None
        return self.competidor.cinturon_en(
            self.arte or reglamentos.del_campeonato(self.campeonato)["arte"]
        )

    def to_dict(self, include_competidor=True):
        data = {
            "id": self.id,
            "campeonato_id": self.campeonato_id,
            "competidor_id": self.competidor_id,
            "arte": self.arte,
            "cinturon": self.cinturon,
            "modalidades": self.modalidades or [],
            "peso": self.peso,
            "grupo_cinturon": self.grupo_cinturon,
            "peso_efectivo": self.peso_efectivo,
            "grupo_cinturon_efectivo": self.grupo_cinturon_efectivo,
            "estado": self.estado or "aceptada",
            "created_by": self.created_by,
            "motivo_rechazo": self.motivo_rechazo,
            # Datos del solicitante (para que el admin vea "solicitado por X" con
            # su club y delegación —país y ciudad— al revisar la inscripción).
            # La delegación es la DEL DOJANG del alumno, no la del maestro: si
            # dirige uno en Cali y otro en Popayán, enseñar siempre la del
            # principal sería sencillamente falso.
            "solicitante": (
                {
                    "id": self.autor.id,
                    "nombre": self.autor.nombre,
                    "rol": self.autor.rol,
                    **_origen_del_alumno(self.autor, self.competidor),
                }
                if self.autor else None
            ),
            "created_at": iso_utc(self.created_at),
        }
        if include_competidor and self.competidor:
            data["competidor"] = self.competidor.to_dict()
        return data

    def __repr__(self):
        return (
            f"<Inscripcion comp={self.competidor_id} camp={self.campeonato_id}>"
        )
