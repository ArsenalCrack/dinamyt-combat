"""
Seed: Categorias "Combate" y "Figuras", las dos formas de puntuar.
"""

from ..extensions import db
from ..models.categoria import Categoria


def seed_categorias():
    """Crea las categorias Combate y Figuras si no estan."""
    # Combate
    cat = Categoria.query.filter_by(slug="combate").first()
    if not cat:
        cat = Categoria(
            nombre="Combate",
            slug="combate",
            descripcion="Combate de Hapkido - puntuacion por jueces de esquina y refereri central.",
            activa=True,
        )
        db.session.add(cat)
        print("  [OK] Categoria 'Combate' creada.")

    # Figuras
    fig = Categoria.query.filter_by(slug="figuras").first()
    if not fig:
        fig = Categoria(
            nombre="Figuras",
            slug="figuras",
            descripcion="Figuras de Hapkido - puntuacion multi-competidor por criterios: Tecnica, Fuerza/Potencia, Equilibrio, Presentacion.",
            activa=True,
        )
        db.session.add(fig)
        print("  [OK] Categoria 'Figuras' creada.")

    db.session.commit()
