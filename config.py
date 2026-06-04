"""
config.py — всё, что зависит от окружения.
Токен берётся из переменной окружения BOT_TOKEN (безопасно для Railway/Koyeb).
"""

import os

# ── Обязательно ───────────────────────────────────────────────
BOT_TOKEN: str = os.environ.get("BOT_TOKEN", "")
if not BOT_TOKEN:
    raise RuntimeError(
        "Переменная окружения BOT_TOKEN не задана. "
        "Задайте её перед запуском: export BOT_TOKEN=<ваш токен>"
    )

# ── Ваш Telegram user_id — бот будет отвечать только вам ──────
# Получить можно у @userinfobot
ALLOWED_USER_ID: int = int(os.environ.get("ALLOWED_USER_ID", "0"))

# ── Путь к базе данных ────────────────────────────────────────
DB_PATH: str = os.environ.get("DB_PATH", "tasks.db")

# ── Временная зона для дат ────────────────────────────────────
TIMEZONE: str = os.environ.get("TIMEZONE", "Europe/Moscow")

# ── Интервал проверки напоминаний (секунды) ───────────────────
SCHEDULER_INTERVAL: int = int(os.environ.get("SCHEDULER_INTERVAL", "60"))

# ── Логирование ───────────────────────────────────────────────
LOG_FILE: str = os.environ.get("LOG_FILE", "bot.log")
LOG_LEVEL: str = os.environ.get("LOG_LEVEL", "INFO")
