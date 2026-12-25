"""Commands and buttons that work only for the shop owner."""
import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

import keyboards as kb
from catalog import money
from database import Database
from texts import STATUS, order_text


def create_router(admin_id: int) -> Router:
    router = Router()
    router.message.filter(F.from_user.id == admin_id)
    router.callback_query.filter(F.from_user.id == admin_id)

    @router.message(Command("orders"))
    async def new_orders(message: Message, db: Database):
        orders = await db.orders_by_status("new")
        if not orders:
            await message.answer("No new orders.")
        for order in orders:
            await message.answer(order_text(order, await db.get_items(order["id"])),
                                 reply_markup=kb.admin_order(order["id"]))

    @router.message(Command("stats"))
    async def stats(message: Message, db: Database):
        data = await db.stats()
        lines = [
            f"{STATUS[s]}: {data.get(s, (0, 0))[0]} · {money(data.get(s, (0, 0))[1])}" for s in STATUS
        ]
        await message.answer("<b>Orders</b>\n\n" + "\n".join(lines))

    @router.callback_query(F.data.startswith(("accept:", "decline:")))
    async def decide(call: CallbackQuery, db: Database, bot: Bot):
        action, raw_id = call.data.split(":")
        order_id = int(raw_id)
        status = "accepted" if action == "accept" else "declined"
        if not await db.set_status(order_id, "new", status):
            await call.answer("This order is already processed.", show_alert=True)
            return
        order = await db.get_order(order_id)
        await call.message.edit_text(order_text(order, await db.get_items(order_id)))
        await call.answer("Done")
        text = (
            f"Good news! Order <b>#{order_id}</b> is accepted. ☕"
            if status == "accepted"
            else f"Sorry, the shop could not accept order <b>#{order_id}</b>."
        )
        try:
            await bot.send_message(order["user_id"], text)
        except TelegramAPIError:
            logging.exception("Could not notify the customer about order %s", order_id)

    return router
