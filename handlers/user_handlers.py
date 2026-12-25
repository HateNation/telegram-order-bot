"""Everything a customer can do: browse, fill the cart, place an order."""
import logging
import re
from html import escape

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import keyboards as kb
from catalog import CATEGORIES, PRODUCTS, PROMO_CODES, money
from database import MAX_QUANTITY, Database
from texts import STATUS, cart_text, order_text

router = Router()
EMPTY = "Your cart is empty. Open the menu and add something tasty."


class Checkout(StatesGroup):
    name = State()
    phone = State()
    confirm = State()
    promo = State()


@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Welcome to <b>Demo Coffee</b>! ☕\n\nChoose drinks and desserts, and I will send your "
        "order to the shop.\n\n<i>This is a demo bot, orders are not real.</i>",
        reply_markup=kb.main_menu(),
    )


@router.message(Command("cancel"))
async def cancel_command(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Cancelled. Your cart is saved.", reply_markup=kb.main_menu())


@router.message(F.text == kb.MENU)
async def menu(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("What would you like?", reply_markup=kb.categories())


@router.message(F.text == kb.CART)
async def cart(message: Message, state: FSMContext, db: Database):
    await state.clear()
    items = await db.get_cart(message.from_user.id)
    if items:
        await message.answer(cart_text(items), reply_markup=kb.cart())
    else:
        await message.answer(EMPTY)


@router.message(F.text == kb.ORDERS)
async def my_orders(message: Message, state: FSMContext, db: Database):
    await state.clear()
    orders = await db.user_orders(message.from_user.id)
    if not orders:
        await message.answer("You have no orders yet.")
        return
    lines = [f"#{o['id']} · {money(o['total'])} · {STATUS[o['status']]}" for o in orders]
    await message.answer("<b>Your last orders</b>\n\n" + "\n".join(lines))


@router.callback_query(F.data == "menu")
async def back_to_menu(call: CallbackQuery):
    await call.message.edit_text("What would you like?", reply_markup=kb.categories())
    await call.answer()


@router.callback_query(F.data.startswith("cat:"))
async def show_category(call: CallbackQuery):
    category = call.data.split(":")[1]
    if category in CATEGORIES:
        await call.message.edit_text(f"<b>{CATEGORIES[category]}</b>", reply_markup=kb.products(category))
    await call.answer()


async def render_product(call: CallbackQuery, product_id: str, quantity: int):
    p = PRODUCTS[product_id]
    await call.message.edit_text(
        f"<b>{p.name}</b> · {money(p.price)}\n{p.description}",
        reply_markup=kb.product(product_id, quantity),
    )


@router.callback_query(F.data.startswith("item:"))
async def show_product(call: CallbackQuery, db: Database):
    product_id = call.data.split(":")[1]
    if product_id in PRODUCTS:
        cart_items = await db.get_cart(call.from_user.id)
        await render_product(call, product_id, cart_items.get(product_id, 0))
    await call.answer()


@router.callback_query(F.data.startswith(("inc:", "dec:")))
async def change_quantity(call: CallbackQuery, db: Database):
    action, product_id = call.data.split(":")
    if product_id not in PRODUCTS:
        await call.answer("This product is no longer available.")
        return
    before = (await db.get_cart(call.from_user.id)).get(product_id, 0)
    after = await db.change_quantity(call.from_user.id, product_id, 1 if action == "inc" else -1)
    # Telegram returns an error if a message is edited without changes
    if after == before:
        await call.answer(f"Maximum is {MAX_QUANTITY}." if action == "inc" else "Not in the cart yet.")
        return
    await render_product(call, product_id, after)
    await call.answer()


@router.callback_query(F.data == "noop")
async def noop(call: CallbackQuery):
    await call.answer()


@router.callback_query(F.data == "cart")
async def open_cart(call: CallbackQuery, db: Database):
    items = await db.get_cart(call.from_user.id)
    if not items:
        await call.answer("Your cart is empty.")
        return
    await call.message.edit_text(cart_text(items), reply_markup=kb.cart())
    await call.answer()


@router.callback_query(F.data == "clear")
async def clear_cart(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    await db.clear_cart(call.from_user.id)
    await call.message.edit_text(EMPTY)
    await call.answer()


@router.callback_query(F.data == "checkout")
async def checkout(call: CallbackQuery, state: FSMContext, db: Database):
    if not await db.get_cart(call.from_user.id):
        await call.answer("Your cart is empty.")
        return
    await state.set_state(Checkout.name)
    await call.message.answer("What is your name?\n\nSend /cancel to stop.")
    await call.answer()


@router.message(Checkout.name)
async def get_name(message: Message, state: FSMContext):
    name = (message.text or "").strip()
    if not 2 <= len(name) <= 50 or name.startswith("/"):
        await message.answer("Please send your name as text, 2 to 50 characters.")
        return
    await state.update_data(name=name)
    await state.set_state(Checkout.phone)
    await message.answer(f"Thanks, {escape(name)}! Now send your phone number, for example +1 555 010 0199.")


def summary_text(items: dict[str, int], data: dict) -> str:
    return (
        f"{cart_text(items, data.get('promo_code', ''))}\n\n"
        f"Name: {escape(data['name'])}\nPhone: {escape(data['phone'])}\n\nIs everything correct?"
    )


@router.message(Checkout.phone)
async def get_phone(message: Message, state: FSMContext, db: Database):
    phone = (message.text or "").strip()
    digits = re.sub(r"\D", "", phone)
    if not re.fullmatch(r"\+?[\d\s()\-]+", phone) or not 7 <= len(digits) <= 15:
        await message.answer("This does not look like a phone number. Please try again.")
        return
    await state.update_data(phone=phone)
    items = await db.get_cart(message.from_user.id)
    if not items:
        await state.clear()
        await message.answer(EMPTY)
        return
    await state.set_state(Checkout.confirm)
    await message.answer(summary_text(items, await state.get_data()), reply_markup=kb.confirm())


@router.callback_query(Checkout.confirm, F.data == "promo")
async def ask_promo(call: CallbackQuery, state: FSMContext):
    await state.set_state(Checkout.promo)
    await call.message.edit_text("Send your promo code.", reply_markup=kb.promo())
    await call.answer()


@router.callback_query(Checkout.promo, F.data == "promo_back")
async def promo_back(call: CallbackQuery, state: FSMContext, db: Database):
    items = await db.get_cart(call.from_user.id)
    if not items:
        await state.clear()
        await call.message.edit_text(EMPTY)
    else:
        await state.set_state(Checkout.confirm)
        await call.message.edit_text(summary_text(items, await state.get_data()), reply_markup=kb.confirm())
    await call.answer()


@router.message(Checkout.promo)
async def get_promo(message: Message, state: FSMContext, db: Database):
    code = (message.text or "").strip().upper()
    if code not in PROMO_CODES:
        await message.answer("This promo code does not work. Check it and send it again, or go back.",
                             reply_markup=kb.promo())
        return
    items = await db.get_cart(message.from_user.id)
    if not items:
        await state.clear()
        await message.answer(EMPTY)
        return
    await state.update_data(promo_code=code)
    await state.set_state(Checkout.confirm)
    await message.answer(summary_text(items, await state.get_data()), reply_markup=kb.confirm())


@router.callback_query(Checkout.confirm, F.data == "confirm")
async def place_order(call: CallbackQuery, state: FSMContext, db: Database, bot: Bot, admin_id: int):
    data = await state.get_data()
    # Clear the state first, so a double tap cannot create two orders
    await state.clear()
    order_id = await db.create_order(call.from_user.id, data["name"], data["phone"], data.get("promo_code", ""))
    if order_id is None:
        await call.answer("Your cart is empty.")
        return
    await call.message.edit_text(
        f"Order <b>#{order_id}</b> is placed! 🎉\nI will message you when the shop accepts it."
    )
    await call.answer()
    order, items = await db.get_order(order_id), await db.get_items(order_id)
    try:
        await bot.send_message(admin_id, "🔔 New order\n\n" + order_text(order, items),
                               reply_markup=kb.admin_order(order_id))
    except TelegramAPIError:
        # The order is saved anyway, the admin can see it with /orders
        logging.exception("Could not notify the admin about order %s", order_id)


@router.callback_query(F.data == "cancel")
async def cancel(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text("Cancelled. Your cart is saved.")
    await call.answer()


@router.callback_query(F.data.in_({"confirm", "promo", "promo_back"}))
async def expired(call: CallbackQuery):
    await call.answer("This checkout is finished. Please open the cart again.", show_alert=True)


@router.message()
async def unknown(message: Message):
    await message.answer("Please use the buttons below.", reply_markup=kb.main_menu())
