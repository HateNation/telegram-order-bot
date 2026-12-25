from html import escape

from catalog import PRODUCTS, money

STATUS = {"new": "🕐 Waiting", "accepted": "✅ Accepted", "declined": "❌ Declined"}


def cart_text(cart: dict[str, int]) -> str:
    lines = [f"{PRODUCTS[p].name} × {q} = {money(PRODUCTS[p].price * q)}" for p, q in cart.items()]
    total = sum(PRODUCTS[p].price * q for p, q in cart.items())
    return "<b>Your cart</b>\n\n" + "\n".join(lines) + f"\n\n<b>Total: {money(total)}</b>"


def order_text(order, items) -> str:
    lines = "\n".join(f"{i['product_name']} × {i['quantity']}" for i in items)
    return (
        f"<b>Order #{order['id']}</b> · {STATUS[order['status']]}\n\n{lines}\n\n"
        f"<b>Total: {money(order['total'])}</b>\n"
        f"Name: {escape(order['name'])}\nPhone: {escape(order['phone'])}"
    )
