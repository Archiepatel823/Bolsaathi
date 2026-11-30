from sqlalchemy import select
from sqlalchemy.orm import joinedload
from app.models.entities import Product, Variant

class CatalogueRepository:
    def __init__(self, db):
        self.db = db

    def variants(self):
        query = (
            select(Variant)
            .options(
                joinedload(Variant.product),
                joinedload(Variant.inventory),
            )
            .join(Product)
            .where(
                Variant.is_active.is_(True),
                Product.is_active.is_(True),
            )
        )

        return self.db.scalars(query).all()

    def variant(self, identifier):
        query = (
            select(Variant)
            .options(
                joinedload(Variant.product),
                joinedload(Variant.inventory),
            )
            .where(Variant.id == identifier)
        )

        return self.db.scalar(query)
