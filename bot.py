import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from config import load_config
from database import Database
from handlers import admin_handlers, user_handlers


def create_dispatcher(db: Database, admin_id: int) -> Dispatcher:
    dp = Dispatcher(db=db, admin_id=admin_id)
    # Admin router goes first, because the user router answers any other message
    dp.include_router(admin_handlers.create_router(admin_id))
    dp.include_router(user_handlers.router)
    return dp


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    config = load_config()
    db = Database(config.database_path)
    await db.connect()
    bot = Bot(config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    try:
        await bot.set_my_commands([
            BotCommand(command="start", description="Open the shop"),
            BotCommand(command="cancel", description="Stop checkout"),
        ])
        await create_dispatcher(db, config.admin_id).start_polling(bot)
    finally:
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
