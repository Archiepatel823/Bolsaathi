import re
from app.core.exceptions import DomainError

ALIASES = {'aadha litre': '500 ml', 'half litre': '500 ml', 'half liter': '500 ml', 'ek litre': '1000 ml', 'one litre': '1000 ml', 'quarter kg': '250 g', 'aadha kilo': '500 g', 'half kg': '500 g', 'one kilo': '1000 g', 'आधा लीटर': '500 ml', 'आधा किलो': '500 g'}


def normalize_size(value: str) -> tuple[int, str]:
    value = value.lower().strip()
    value = ALIASES.get(value, value)
    match = re.fullmatch(r'(\d+(?:\.\d+)?)\s*(ml|l|litre|liter|g|kg|kilo)', value)
    if not match:
        raise DomainError('Please specify one pack size, such as 500 ml or 1 kg. Pack count is separate.')
    amount, unit = float(match[1]), match[2]
    if unit in ('l', 'litre', 'liter', 'kg', 'kilo'): amount *= 1000
    if amount <= 0 or not amount.is_integer(): raise DomainError('Invalid pack size.')
    return int(amount), 'ml' if unit in ('ml', 'l', 'litre', 'liter') else 'g'
