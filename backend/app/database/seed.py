from sqlalchemy import select

from app.database.session import transaction
from app.database.demo_catalogue import EXTRA_PRODUCTS, ORIGINAL_EXTRAS
from app.models.entities import Category, Product, Variant, Inventory, Review


PRODUCTS = [
    ("Aashirvaad Atta", "Aashirvaad", "Staples", 1000, "g", 6500, "atta aata flour आटा"),
    ("Fortune Atta", "Fortune", "Staples", 1000, "g", 5800, "atta aata flour आटा"),
    ("Amul Milk", "Amul", "Dairy", 500, "ml", 2900, "milk doodh दूध"),
    ("Amul Butter", "Amul", "Dairy", 100, "g", 5800, "butter makhan मक्खन"),
    ("Tata Tea Gold", "Tata", "Beverages", 250, "g", 14500, "tea chai चाय"),
    ("Fortune Sunflower Oil", "Fortune", "Staples", 1000, "ml", 14500, "oil tel तेल"),
    ("India Gate Basmati Rice", "India Gate", "Staples", 1000, "g", 11000, "rice chawal चावल"),
    ("Tata Salt", "Tata", "Staples", 1000, "g", 2500, "salt namak नमक"),
]


def seed(factory=None):
    kwargs = {"factory": factory} if factory else {}

    with transaction(**kwargs) as db:
        for index, (name, brand, category, size, unit, price, aliases) in enumerate(PRODUCTS):
            sku = f"BS-{index + 1:03}"

            if db.scalar(select(Variant).where(Variant.sku == sku)):
                continue

            category_obj = db.scalar(
                select(Category).where(Category.name == category)
            )

            if not category_obj:
                category_obj = Category(name=category)
                db.add(category_obj)
                db.flush()

            product = Product(
                name=name,
                brand=brand,
                category_id=category_obj.id,
                description=f"{name} for your everyday essentials.",
                aliases=aliases,
            )
            db.add(product)
            db.flush()

            variant = Variant(
                product_id=product.id,
                sku=sku,
                variant_size=size,
                unit=unit,
                price=price,
            )
            db.add(variant)
            db.flush()

            db.add(Inventory(variant_id=variant.id, available_quantity=50))

        for name, size, unit, price, description in ORIGINAL_EXTRAS:
            product = db.scalar(
                select(Product).where(Product.name == name)
            )
            product.description = description

            add_variant(
                db, product, f"DEMO-{name}-{size}", size, unit, price
            )

        for name, brand, category, aliases, description, variants in EXTRA_PRODUCTS:
            product = db.scalar(
                select(Product).where(Product.name == name)
            )

            if not product:
                category_obj = db.scalar(
                    select(Category).where(Category.name == category)
                )

                if not category_obj:
                    category_obj = Category(name=category)
                    db.add(category_obj)
                    db.flush()

                product = Product(
                    name=name,
                    brand=brand,
                    category_id=category_obj.id,
                    aliases=aliases,
                    description=description,
                )
                db.add(product)
                db.flush()

            for size, unit, price in variants:
                add_variant(
                    db, product, f"DEMO-{name}-{size}", size, unit, price
                )

        comments = [
            "Good everyday quality.",
            "Useful pack size and good value.",
            "A reliable kitchen essential.",
        ]
        star_ratings = ([5, 4, 5], [4, 4, 5], [5, 5, 5])

        products = db.scalars(
            select(Product).order_by(Product.name)
        )

        for index, product in enumerate(products):
            ratings = star_ratings[index % 3]

            for number, stars in enumerate(ratings):
                seed_key = f"sample:{product.id}:{number}"

                existing_review = db.scalar(
                    select(Review).where(Review.seed_key == seed_key)
                )

                if existing_review:
                    continue

                db.add(
                    Review(
                        product_id=product.id,
                        seed_key=seed_key,
                        stars=stars,
                        comment=comments[number],
                        is_demo=True,
                    )
                )


def add_variant(db, product, sku, size, unit, price):
    existing_variant = db.scalar(
        select(Variant).where(Variant.sku == sku)
    )

    if existing_variant:
        return

    variant = Variant(
        product_id=product.id,
        sku=sku,
        variant_size=size,
        unit=unit,
        price=price,
    )
    db.add(variant)
    db.flush()

    db.add(
        Inventory(
            variant_id=variant.id,
            available_quantity=50,
        )
    )


if __name__ == "__main__":
    seed()
