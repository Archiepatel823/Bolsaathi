from sqlalchemy import select
from app.database.session import transaction
from app.models.entities import Category, Product, Variant, Inventory, Review
from app.database.demo_catalogue import EXTRA_PRODUCTS, ORIGINAL_EXTRAS

PRODUCTS = [
    ('Aashirvaad Atta', 'Aashirvaad', 'Staples', 1000, 'g', 6500, 'atta aata flour आटा'),
    ('Fortune Atta', 'Fortune', 'Staples', 1000, 'g', 5800, 'atta aata flour आटा'),
    ('Amul Milk', 'Amul', 'Dairy', 500, 'ml', 2900, 'milk doodh दूध'),
    ('Amul Butter', 'Amul', 'Dairy', 100, 'g', 5800, 'butter makhan मक्खन'),
    ('Tata Tea Gold', 'Tata', 'Beverages', 250, 'g', 14500, 'tea chai चाय'),
    ('Fortune Sunflower Oil', 'Fortune', 'Staples', 1000, 'ml', 14500, 'oil tel तेल'),
    ('India Gate Basmati Rice', 'India Gate', 'Staples', 1000, 'g', 11000, 'rice chawal चावल'),
    ('Tata Salt', 'Tata', 'Staples', 1000, 'g', 2500, 'salt namak नमक'),
]


def seed(factory=None):
    kwargs = {'factory': factory} if factory else {}
    with transaction(**kwargs) as db:
        for i, (name, brand, category, size, unit, price, aliases) in enumerate(PRODUCTS):
            if db.scalar(select(Variant).where(Variant.sku == f'BS-{i+1:03}')): continue
            cat = db.scalar(select(Category).where(Category.name == category))
            if not cat:
                cat = Category(name=category); db.add(cat); db.flush()
            p = Product(name=name, brand=brand, category_id=cat.id, description=f'{name} for your everyday essentials.', aliases=aliases)
            db.add(p); db.flush()
            v = Variant(product_id=p.id, sku=f'BS-{i+1:03}', variant_size=size, unit=unit, price=price)
            db.add(v); db.flush()
            db.add(Inventory(variant_id=v.id, available_quantity=50))
        for name, size, unit, price, description in ORIGINAL_EXTRAS:
            p = db.scalar(select(Product).where(Product.name == name))
            p.description = description
            add_variant(db, p, f'DEMO-{name}-{size}', size, unit, price)
        for name, brand, category, aliases, description, variants in EXTRA_PRODUCTS:
            p = db.scalar(select(Product).where(Product.name == name))
            if not p:
                cat = db.scalar(select(Category).where(Category.name == category))
                if not cat:
                    cat = Category(name=category); db.add(cat); db.flush()
                p = Product(name=name, brand=brand, category_id=cat.id, aliases=aliases, description=description)
                db.add(p); db.flush()
            for size, unit, price in variants:
                add_variant(db, p, f'DEMO-{name}-{size}', size, unit, price)
        for index, p in enumerate(db.scalars(select(Product).order_by(Product.name))):
            for number, stars in enumerate(([5,4,5], [4,4,5], [5,5,5])[index % 3]):
                key = f'sample:{p.id}:{number}'
                if not db.scalar(select(Review).where(Review.seed_key == key)):
                    db.add(Review(product_id=p.id, seed_key=key, stars=stars, comment=['Good everyday quality.', 'Useful pack size and good value.', 'A reliable kitchen essential.'][number], is_demo=True))


def add_variant(db, product, sku, size, unit, price):
    if db.scalar(select(Variant).where(Variant.sku == sku)): return
    variant = Variant(product_id=product.id, sku=sku, variant_size=size, unit=unit, price=price)
    db.add(variant); db.flush()
    db.add(Inventory(variant_id=variant.id, available_quantity=50))


if __name__ == '__main__': seed()
