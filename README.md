# 📋 Telegram Task Bot

Личный Telegram-бот для управления задачами с напоминаниями.
Понимает русский язык, хранит всё в SQLite, работает 24/7.

---

## 🚀 Быстрый старт (локально)

```bash
# 1. Клонируем / распаковываем проект
cd tg-task-bot

# 2. Устанавливаем зависимости
pip install -r requirements.txt

# 3. Задаём переменные окружения
export BOT_TOKEN="токен от @BotFather"
export ALLOWED_USER_ID="ваш_id"   # получить у @userinfobot

# 4. Запускаем
python bot.py
```

---

## 🐳 Docker Compose (рекомендуется)

```bash
cp .env.example .env
# Отредактируйте .env — вставьте BOT_TOKEN и ALLOWED_USER_ID

docker compose up -d          # запуск в фоне
docker compose logs -f        # смотреть логи
docker compose down           # остановить
```

---

## ☁️ Деплой на Railway (бесплатно)

1. Зарегистрируйтесь на [railway.app](https://railway.app)
2. New Project → Deploy from GitHub (или загрузите папку через Railway CLI)
3. В разделе **Variables** добавьте:
   - `BOT_TOKEN` = ваш токен
   - `ALLOWED_USER_ID` = ваш Telegram ID
   - `TIMEZONE` = Europe/Moscow
4. Railway автоматически найдёт `Dockerfile` и запустит бота
5. Чтобы сохранить базу данных между деплоями — добавьте Volume:
   - Mount path: `/app/data`

> ⚠️ На бесплатном тарифе Railway приложение «засыпает» при отсутствии HTTP-трафика.
> Чтобы бот работал постоянно, добавьте в сервис фиктивный HTTP-эндпоинт (webhook вместо polling)
> или используйте платный тариф ($5/мес).

---

## ☁️ Деплой на Koyeb (бесплатно, не засыпает)

1. Зарегистрируйтесь на [koyeb.com](https://koyeb.com)
2. Create App → Docker
3. Укажите образ: `ghcr.io/ваш-юзер/tg-task-bot:latest`
   (или push вручную через `docker build` + Docker Hub)
4. Добавьте Environment Variables (те же, что выше)
5. Добавьте Persistent Volume → `/app/data`
6. Deploy

Koyeb предоставляет 1 бесплатный инстанс без авто-сна.

---

## 💬 Примеры команд

| Вы пишете | Что происходит |
|-----------|----------------|
| `Купить молоко до 20:00` | Задача + напоминание в 19:45 |
| `Сделать отчёт через 2 часа` | Задача + напоминание через 2ч |
| `Напомни каждый вторник в 10:00 созвон` | Повторяющаяся задача |
| `Каждый день в 09:00 зарядка` | Ежедневное напоминание |
| `/list` | Список незавершённых задач |
| `/done 2` | Отметить задачу #2 выполненной |
| `Выполнено 2` | То же самое, текстом |
| `/delete 3` | Удалить задачу #3 |
| `Позвонить маме !1` | Задача с высоким приоритетом 🔴 |

---

## 📁 Структура проекта

```
tg-task-bot/
├── bot.py          # Точка входа, регистрация обработчиков
├── config.py       # Конфигурация из переменных окружения
├── database.py     # SQLite: схема и CRUD
├── handlers.py     # Обработчики команд и свободного текста
├── parser.py       # Парсер дат и правил повторения
├── scheduler.py    # APScheduler — проверка напоминаний
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

---

## ⚙️ Переменные окружения

| Переменная | Обязательно | Описание |
|------------|-------------|----------|
| `BOT_TOKEN` | ✅ | Токен бота от @BotFather |
| `ALLOWED_USER_ID` | Рекомендуется | Ваш Telegram ID (защита от чужих) |
| `TIMEZONE` | — | Временная зона (по умолч. `Europe/Moscow`) |
| `DB_PATH` | — | Путь к базе (по умолч. `tasks.db`) |
| `SCHEDULER_INTERVAL` | — | Интервал проверки в сек. (по умолч. `60`) |
| `LOG_FILE` | — | Файл логов (по умолч. `bot.log`) |
| `LOG_LEVEL` | — | `DEBUG` / `INFO` / `WARNING` |

---

## 🔁 Правила повторения

Бот понимает:
- `каждый день в 09:00` → `daily:09:00`
- `по понедельникам в 10:00` → `weekly:mon:10:00`
- `каждый вторник в 15:30` → `weekly:tue:15:30`
- `каждое утро` → `daily:09:00`
- `каждый вечер` → `daily:20:00`
- `каждый час` → `hourly`

---

## 🗄️ Схема базы данных

```sql
CREATE TABLE tasks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    text       TEXT    NOT NULL,
    deadline   TEXT,              -- ISO-8601 или NULL
    status     TEXT    DEFAULT 'pending',  -- pending|done|deleted
    priority   INTEGER DEFAULT 2,          -- 1=высокий 2=нормальный 3=низкий
    recurrence TEXT,              -- правило повторения или NULL
    created_at TEXT    DEFAULT (datetime('now'))
);

CREATE TABLE reminders (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id    INTEGER REFERENCES tasks(id) ON DELETE CASCADE,
    send_at    TEXT    NOT NULL,  -- ISO-8601
    sent       INTEGER DEFAULT 0,
    created_at TEXT    DEFAULT (datetime('now'))
);
```
