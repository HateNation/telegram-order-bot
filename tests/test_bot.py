"""Runs the real handlers against a fake Telegram server, no token needed."""
import sys
from datetime import datetime
from pathlib import Path

import aiosqlite
import pytest
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update, User

sys.path.insert(0, str(Path(__file__).parent.parent))
import handlers.user_handlers as uh  # noqa: E402
from bot import create_dispatcher  # noqa: E402
from database import MAX_QUANTITY, Database  # noqa: E402

USER, ADMIN = 100, 999


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls = []

    async def close(self): ...

    async def stream_content(self, *a, **k):
        yield b""

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, (SendMessage, EditMessageText)):
            return Message(message_id=1, date=datetime.now(),
                           chat=Chat(id=method.chat_id, type="private"), text=method.text)
        return True


class App:
    def __init__(self, db):
        self.db, self.session, self.n = db, FakeSession(), 0
        self.bot = Bot("1:TEST", session=self.session, default=DefaultBotProperties(parse_mode="HTML"))
        uh.router._parent_router = None
        self.dp = create_dispatcher(db, ADMIN)

    async def _feed(self, **kw):
        self.n += 1
        self.session.calls.clear()
        await self.dp.feed_update(self.bot, Update(update_id=self.n, **kw))
        return list(self.session.calls)

    def _msg(self, uid, text):
        return Message(message_id=self.n + 1, date=datetime.now(), text=text,
                       chat=Chat(id=uid, type="private"), from_user=User(id=uid, is_bot=False, first_name="A"))

    async def say(self, text, uid=USER):
        return await self._feed(message=self._msg(uid, text))

    async def tap(self, data, uid=USER):
        return await self._feed(callback_query=CallbackQuery(
            id="1", chat_instance="1", data=data, message=self._msg(uid, "x"),
            from_user=User(id=uid, is_bot=False, first_name="A")))


@pytest.fixture
async def app(tmp_path):
    db = Database(str(tmp_path / "t.db"))
    await db.connect()
    yield App(db)
    await db.close()


async def order(app):
    for d in ("inc:latte", "inc:latte", "inc:brownie", "checkout"):
        await app.tap(d)
    await app.say("Anna <b>")
    await app.say("+1 555 010 0199")
    return await app.tap("confirm")


async def test_full_order(app):
    assert "Welcome" in (await app.say("/start"))[0].text
    calls = await order(app)
    admin = next(c for c in calls if isinstance(c, SendMessage))
    assert admin.chat_id == ADMIN and "$12.30" in admin.text and "Anna &lt;b&gt;" in admin.text
    assert await app.db.get_cart(USER) == {}
    calls = await app.tap("accept:1", ADMIN)
    assert any(isinstance(c, SendMessage) and c.chat_id == USER and "accepted" in c.text for c in calls)
    assert "Accepted" in (await app.say("📦 My orders"))[0].text


async def test_double_confirm_creates_one_order(app):
    await order(app)
    await app.tap("confirm")
    assert len(await app.db.user_orders(USER)) == 1


async def test_order_is_processed_once(app):
    await order(app)
    await app.tap("accept:1", ADMIN)
    calls = await app.tap("decline:1", ADMIN)
    assert [type(c) for c in calls] == [AnswerCallbackQuery]
    assert (await app.db.get_order(1))["status"] == "accepted"


async def test_customer_cannot_use_admin_features(app):
    await order(app)
    await app.tap("accept:1", USER)
    assert (await app.db.get_order(1))["status"] == "new"
    assert "buttons" in (await app.say("/stats"))[0].text


async def test_bad_input(app):
    await app.tap("inc:latte")
    await app.tap("checkout")
    assert "2 to 50" in (await app.say("A"))[0].text
    await app.say("Anna")
    for bad in ("abc", "123", "+" + "1" * 16):
        assert "phone number" in (await app.say(bad))[0].text


async def to_confirm(app):
    for d in ("inc:latte", "inc:latte", "inc:brownie", "checkout"):
        await app.tap(d)
    await app.say("Anna")
    await app.say("+1 555 010 0199")


async def test_promo_code(app):
    await to_confirm(app)
    assert "promo code" in (await app.tap("promo"))[0].text
    assert "does not work" in (await app.say("NOPE"))[0].text
    text = (await app.say(" coffee10 "))[0].text
    assert "COFFEE10: −$1.23" in text and "Total: $11.07" in text
    admin = next(c for c in await app.tap("confirm") if isinstance(c, SendMessage))
    assert "COFFEE10: −$1.23" in admin.text and "Total: $11.07" in admin.text
    saved = await app.db.get_order(1)
    assert (saved["total"], saved["discount"], saved["promo_code"]) == (1107, 123, "COFFEE10")


async def test_promo_back_keeps_full_price(app):
    await to_confirm(app)
    await app.tap("promo")
    assert "Total: $12.30" in (await app.tap("promo_back"))[0].text
    await app.tap("confirm")
    assert (await app.db.get_order(1))["total"] == 1230


async def test_promo_code_is_not_kept_for_next_order(app):
    await to_confirm(app)
    await app.tap("promo")
    await app.say("COFFEE10")
    await app.tap("confirm")
    await order(app)
    assert (await app.db.get_order(2))["total"] == 1230


async def test_old_database_is_upgraded(tmp_path):
    path = str(tmp_path / "old.db")
    async with aiosqlite.connect(path) as old:
        await old.execute(
            "CREATE TABLE orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, "
            "name TEXT NOT NULL, phone TEXT NOT NULL, total INTEGER NOT NULL, "
            "status TEXT NOT NULL DEFAULT 'new', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        await old.execute("INSERT INTO orders (user_id, name, phone, total) VALUES (100, 'A', '1', 500)")
        await old.commit()
    for _ in range(2):  # the second start must not try to add the columns again
        db = Database(path)
        await db.connect()
        saved = await db.get_order(1)
        await db.close()
        assert (saved["total"], saved["discount"], saved["promo_code"]) == (500, 0, "")


async def test_quantity_limits(app):
    assert not any(isinstance(c, EditMessageText) for c in await app.tap("dec:latte"))
    for _ in range(MAX_QUANTITY + 1):
        calls = await app.tap("inc:latte")
    assert (await app.db.get_cart(USER))["latte"] == MAX_QUANTITY
    assert not any(isinstance(c, EditMessageText) for c in calls)


async def test_cancel_keeps_cart(app):
    await app.tap("inc:latte")
    await app.tap("checkout")
    assert "Cancelled" in (await app.say("/cancel"))[0].text
    assert await app.db.get_cart(USER) == {"latte": 1}


async def test_empty_cart_and_admin_stats(app):
    assert [type(c) for c in await app.tap("checkout")] == [AnswerCallbackQuery]
    await order(app)
    assert "$12.30" in (await app.say("/stats", ADMIN))[0].text
    assert "Order #1" in (await app.say("/orders", ADMIN))[0].text
