"""
Modelo: Categoria
Las dos formas de puntuar: "Combate" y "Figuras". Las reglas de cada una las
pone el reglamento del campeonato (app/reglamentos).
"""

from datetime import datetime, timezone
from ..extensions import db
from ..timeutil import iso_utc


class Categoria(db.Model):
    __tablename__ = "categorias"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False, index=True)
    descripcion = db.Column(db.Text, nullable=True)
    activa = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    # Relaciones
    sesiones = db.relationship(
        "SesionTatami", backref="categoria", lazy="dynamic"
    )
    combates = db.relationship(
        "Combate", backref="categoria", lazy="dynamic"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "nombre": self.nombre,
            "slug": self.slug,
            "descripcion": self.descripcion,
            "activa": self.activa,
            "created_at": iso_utc(self.created_at),
        }

    def __repr__(self):
        return f"<Categoria {self.nombre}>"
