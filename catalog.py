"""Demo products. Prices are in cents, so totals are always exact."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    id: str
    category: str
    name: str
    description: str
    price: int


CATEGORIES = {"coffee": "☕ Coffee", "dessert": "🍰 Desserts"}

PRODUCTS = {
    p.id: p
    for p in (
        Product("espresso", "coffee", "Espresso", "Strong and short, 30 ml.", 250),
        Product("latte", "coffee", "Latte", "Espresso with steamed milk, 300 ml.", 420),
        Product("coldbrew", "coffee", "Cold Brew", "Brewed for 16 hours, 350 ml.", 480),
        Product("cheesecake", "dessert", "Cheesecake", "Classic New York style slice.", 550),
        Product("brownie", "dessert", "Brownie", "Dark chocolate and walnuts.", 390),
    )
}


def money(cents: int) -> str:
    return f"${cents // 100}.{cents % 100:02d}"
