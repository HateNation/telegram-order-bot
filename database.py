"""SQLite storage for carts and orders."""
import aiosqlite

from catalog import PRODUCTS, discount

SCHEMA = """
CREATE TABLE IF NOT EXISTS cart (
    user_id INTEGER NOT NULL,
    product_id TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (user_id, product_id)
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    total INTEGER NOT NULL,  -- to pay, the discount is already subtracted
    discount INTEGER NOT NULL DEFAULT 0,
    promo_code TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'new',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS order_items (
    order_id INTEGER NOT NULL REFERENCES orders(id),
    product_name TEXT NOT NULL,
    price INTEGER NOT NULL,
    quantity INTEGER NOT NULL
);
"""
MAX_QUANTITY = 20


class Database:
    def __init__(self, path: str):
        self.path = path
        self.db: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self.db = await aiosqlite.connect(self.path)
        self.db.row_factory = aiosqlite.Row
        await self.db.executescript(SCHEMA)
        # Databases created before promo codes do not have these columns
        columns = {r["name"] for r in await self.db.execute_fetchall("PRAGMA table_info(orders)")}
        if "discount" not in columns:
            await self.db.execute("ALTER TABLE orders ADD COLUMN discount INTEGER NOT NULL DEFAULT 0")
        if "promo_code" not in columns:
            await self.db.execute("ALTER TABLE orders ADD COLUMN promo_code TEXT NOT NULL DEFAULT ''")
        await self.db.commit()

    async def close(self) -> None:
        if self.db:
            await self.db.close()

    async def change_quantity(self, user_id: int, product_id: str, delta: int) -> int:
        """Add or remove items. Returns the new quantity."""
        cart = await self.get_cart(user_id)
        quantity = max(0, min(MAX_QUANTITY, cart.get(product_id, 0) + delta))
        if quantity:
            await self.db.execute(
                "INSERT INTO cart VALUES (?, ?, ?) "
                "ON CONFLICT (user_id, product_id) DO UPDATE SET quantity = excluded.quantity",
                (user_id, product_id, quantity),
            )
        else:
            await self.db.execute(
                "DELETE FROM cart WHERE user_id = ? AND product_id = ?", (user_id, product_id)
            )
        await self.db.commit()
        return quantity

    async def get_cart(self, user_id: int) -> dict[str, int]:
        rows = await self.db.execute_fetchall(
            "SELECT product_id, quantity FROM cart WHERE user_id = ? ORDER BY rowid", (user_id,)
        )
        return {r["product_id"]: r["quantity"] for r in rows if r["product_id"] in PRODUCTS}

    async def clear_cart(self, user_id: int) -> None:
        await self.db.execute("DELETE FROM cart WHERE user_id = ?", (user_id,))
        await self.db.commit()

    async def create_order(self, user_id: int, name: str, phone: str, promo_code: str = "") -> int | None:
        """Turn the cart into an order. Returns None if the cart is empty."""
        cart = await self.get_cart(user_id)
        if not cart:
            return None
        total = sum(PRODUCTS[p].price * q for p, q in cart.items())
        saved = discount(total, promo_code)
        cursor = await self.db.execute(
            "INSERT INTO orders (user_id, name, phone, total, discount, promo_code) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, name, phone, total - saved, saved, promo_code),
        )
        order_id = cursor.lastrowid
        await self.db.executemany(
            "INSERT INTO order_items VALUES (?, ?, ?, ?)",
            [(order_id, PRODUCTS[p].name, PRODUCTS[p].price, q) for p, q in cart.items()],
        )
        await self.db.execute("DELETE FROM cart WHERE user_id = ?", (user_id,))
        await self.db.commit()
        return order_id

    async def get_order(self, order_id: int):
        rows = list(await self.db.execute_fetchall("SELECT * FROM orders WHERE id = ?", (order_id,)))
        return rows[0] if rows else None

    async def get_items(self, order_id: int):
        return await self.db.execute_fetchall(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY rowid", (order_id,)
        )

    async def user_orders(self, user_id: int, limit: int = 5):
        return list(await self.db.execute_fetchall(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC LIMIT ?", (user_id, limit)
        ))

    async def orders_by_status(self, status: str):
        return list(await self.db.execute_fetchall(
            "SELECT * FROM orders WHERE status = ? ORDER BY id", (status,)
        ))

    async def set_status(self, order_id: int, old: str, new: str) -> bool:
        """Change status only if it is still `old`, so two taps cannot conflict."""
        cursor = await self.db.execute(
            "UPDATE orders SET status = ? WHERE id = ? AND status = ?", (new, order_id, old)
        )
        await self.db.commit()
        return cursor.rowcount == 1

    async def stats(self):
        rows = await self.db.execute_fetchall(
            "SELECT status, COUNT(*) AS n, SUM(total) AS total FROM orders GROUP BY status"
        )
        return {r["status"]: (r["n"], r["total"]) for r in rows}
