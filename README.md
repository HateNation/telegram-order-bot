# Demo order bot

A Telegram bot for a small shop: menu, cart, checkout and an owner panel.
Python 3.11+, aiogram 3, SQLite. This is a demo project, the shop is not real.

Need a bot like this for your business? [Order it on Fiverr](https://www.fiverr.com/kostiantin_27/create-a-custom-telegram-bot-using-python-and-aiogram-2cd5).

## Features

Customer: menu with categories, cart, checkout with name, phone and promo code, order history, status messages.

Owner: a message for every new order with Accept and Decline buttons, `/orders`, `/stats`.

## Run on Windows

```
git clone https://github.com/HateNation/telegram-order-bot.git
cd telegram-order-bot
```

Quick way: double-click `start.bat`. It installs everything, opens `.env` for the token and ID, then starts the bot.

Manual way:

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy the token.
2. Get your numeric ID from [@userinfobot](https://t.me/userinfobot).
3. In the project folder run:

```
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

4. Open `.env`, fill in `BOT_TOKEN` and `ADMIN_ID`.
5. Send `/start` to your new bot, so it is allowed to write to you.
6. Run `python bot.py`.

Never publish the `.env` file: anyone with the token controls the bot.

## Change the menu

Edit `catalog.py`. Prices are in cents: `420` means $4.20.
Promo codes are in `PROMO_CODES` in the same file: code and discount in percent.

## Tests

```
pip install pytest pytest-asyncio
python -m pytest
```

The tests use a fake Telegram server, no token is needed.

## Limits

Checkout steps are kept in memory: after a restart the customer opens the cart again.
Carts and orders are stored in SQLite and are not lost. There is no online payment.
