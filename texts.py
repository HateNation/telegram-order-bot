from html import escape

from catalog import PRODUCTS, discount, money

STATUS = {"new": "🕐 Waiting", "accepted": "✅ Accepted", "declined": "❌ Declined"}


def cart_text(cart: dict[str, int], promo_code: str = "") -> str:
    lines = [f"{PRODUCTS[p].name} × {q} = {money(PRODUCTS[p].price * q)}" for p, q in cart.items()]
    total = sum(PRODUCTS[p].price * q for p, q in cart.items())
    text = "<b>Your cart</b>\n\n" + "\n".join(lines) + "\n\n"
    saved = discount(total, promo_code)
    if saved:
        text += f"Promo code {promo_code}: −{money(saved)}\n"
    return text + f"<b>Total: {money(total - saved)}</b>"


def order_text(order, items) -> str:
    lines = "\n".join(f"{i['product_name']} × {i['quantity']}" for i in items)
    promo = f"Promo code {order['promo_code']}: −{money(order['discount'])}\n" if order["discount"] else ""
    return (
        f"<b>Order #{order['id']}</b> · {STATUS[order['status']]}\n\n{lines}\n\n"
        f"{promo}<b>Total: {money(order['total'])}</b>\n"
        f"Name: {escape(order['name'])}\nPhone: {escape(order['phone'])}"
    )
