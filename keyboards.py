from aiogram.types import InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from catalog import CATEGORIES, PRODUCTS, money

MENU, CART, ORDERS = "📋 Menu", "🛒 Cart", "📦 My orders"


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=MENU), KeyboardButton(text=CART)], [KeyboardButton(text=ORDERS)]],
        resize_keyboard=True,
    )


def categories() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for key, title in CATEGORIES.items():
        kb.button(text=title, callback_data=f"cat:{key}")
    return kb.adjust(2).as_markup()


def products(category: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for p in PRODUCTS.values():
        if p.category == category:
            kb.button(text=f"{p.name} · {money(p.price)}", callback_data=f"item:{p.id}")
    kb.button(text="⬅️ Back", callback_data="menu")
    return kb.adjust(1).as_markup()


def product(product_id: str, quantity: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="➖", callback_data=f"dec:{product_id}")
    kb.button(text=f"{quantity} in cart", callback_data="noop")
    kb.button(text="➕", callback_data=f"inc:{product_id}")
    kb.button(text="⬅️ Back", callback_data=f"cat:{PRODUCTS[product_id].category}")
    kb.button(text="🛒 Open cart", callback_data="cart")
    return kb.adjust(3, 2).as_markup()


def cart() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Checkout", callback_data="checkout")
    kb.button(text="🗑 Clear", callback_data="clear")
    return kb.adjust(2).as_markup()


def confirm() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Place order", callback_data="confirm")
    kb.button(text="✖️ Cancel", callback_data="cancel")
    kb.button(text="🎟 Promo code", callback_data="promo")
    return kb.adjust(2, 1).as_markup()


def promo() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ Back", callback_data="promo_back")
    return kb.as_markup()


def admin_order(order_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Accept", callback_data=f"accept:{order_id}")
    kb.button(text="❌ Decline", callback_data=f"decline:{order_id}")
    return kb.adjust(2).as_markup()
