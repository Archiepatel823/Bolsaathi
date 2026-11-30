"""Comparable pack recommendations based only on catalogue prices and recorded reviews."""
FAMILIES = ('atta', 'milk', 'butter', 'tea', 'oil', 'rice', 'salt', 'dal')


def family(aliases: str) -> str:
    return next((word for word in FAMILIES if word in aliases.lower().split()), '')


def compare_products(products: list[dict]) -> list[dict]:
    groups = {}
    for product in products:
        key = (family(product['aliases']) or product['id'], product['size'])
        groups.setdefault(key, []).append(product)
    comparisons = []
    for (kind, size), options in groups.items():
        if len(options) < 2: continue
        rated = [p for p in options if p['stock'] > 0 and p['rating']['count'] > 0]
        best = min(rated, key=lambda p: (-p['rating']['average'], -p['rating']['count'], p['price'], p['name'])) if rated else None
        comparisons.append({
            'product_type': kind, 'pack_size': size,
            'options': [{'name': p['name'], 'variant_id': p['variant_id'], 'price': p['price'], 'rating': p['rating'], 'in_stock': p['stock'] > 0} for p in options],
            'recommended_variant_id': best['variant_id'] if best else None,
            'recommended_name': best['name'] if best else None,
            'reason': 'Highest average stars for this pack size among in-stock options; ties use review count, then lower price.' if best else 'No in-stock reviewed option to recommend.',
            'caveat': 'Ratings include labelled sample reviews and may have small sample sizes. This is a demo recommendation, not verified product quality.',
            'requires_user_choice': True,
        })
    return comparisons
