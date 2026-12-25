"""Settings are read from the .env file."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_id: int
    database_path: str


def load_config() -> Config:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    admin_id = os.getenv("ADMIN_ID", "").strip()
    if not token:
        raise SystemExit("BOT_TOKEN is empty. Copy .env.example to .env and fill it in.")
    if not admin_id.isdigit():
        raise SystemExit("ADMIN_ID must be a number. Ask @userinfobot for your ID.")
    return Config(token, int(admin_id), os.getenv("DATABASE_PATH") or "orders.db")
