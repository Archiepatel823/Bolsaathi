from sqlalchemy import select
from app.models.entities import Product, Variant


class CatalogueRepository:
    def __init__(self, db): self.db = db

    def variants(self):
        return self.db.scalars(select(Variant).join(Product).where(Variant.is_active.is_(True), Product.is_active.is_(True))).all()

    def variant(self, identifier): return self.db.get(Variant, identifier)
