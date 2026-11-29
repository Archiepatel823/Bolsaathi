from sqlalchemy import select
from app.database.session import transaction
from app.models.entities import Category, Product, Variant, Inventory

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


if __name__ == '__main__': seed()
