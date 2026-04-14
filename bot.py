#!/usr/bin/env python3
"""Telegram bot for class schedule notifications - Course Ю-4,10-2025-5."""

import json
import logging
import os
import sqlite3
import threading
from datetime import datetime, date, timedelta, time as dt_time
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

# ── Configuration ───────────────────────────────────────────────────────────

BOT_TOKEN = "8506373979:AAHoM4N_hx4d2t3W2CsSvIwI8XSuhyiemc0"
ADMIN_ID = 8155558212
DB_PATH = "bot_data.db"
PORT = int(os.environ.get("PORT", 10000))
RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL", "")
MSK = ZoneInfo("Europe/Moscow")
SEMESTER_START = date(2026, 3, 2)   # First Monday
SEMESTER_END = date(2026, 7, 28)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ── Schedule Data ───────────────────────────────────────────────────────────
# week: 1 = нечётная, 2 = чётная, 0 = обе недели

SCHEDULE = {
    0: [  # Понедельник
        {
            "time": "17:40", "end": "19:15", "week": 1,
            "subject": "Конституционное право",
            "type": "лекция/практика",
            "teacher": "Леженин А.В.",
            "link": "https://jazz.sber.ru/owdisl?psw=OBsJEh9cBEQLCw4EQEgTVwQBEw",
        },
        {
            "time": "17:40", "end": "19:15", "week": 2,
            "subject": "Юридическая психология",
            "type": "лекция/практика",
            "teacher": "Потанина И.В.",
            "link": "https://jazz.sber.ru/psp3ep?psw=OAQWXEcNUEQeFBFKGBlHVxEeDA",
        },
        {
            "time": "19:25", "end": "20:55", "week": 1,
            "subject": "История России",
            "type": "лекция",
            "teacher": "Мещерякова А.О.",
            "link": "https://jazz.sber.ru/snvuse?psw=OBQOCksSVB4ABAkcFAZDDQ8OFA",
        },
        {
            "time": "19:25", "end": "20:55", "week": 2,
            "subject": "История России",
            "type": "практика",
            "teacher": "Мещерякова А.О.",
            "link": "https://jazz.sber.ru/snvuse?psw=OBQOCksSVB4ABAkcFAZDDQ8OFA",
        },
    ],
    1: [  # Вторник
        {
            "time": "17:40", "end": "19:15", "week": 1,
            "subject": "История государства и права зарубежных стран",
            "type": "лекция",
            "teacher": "Ливенцев Д.В.",
            "link": "https://salutejazz.ru/calls/dy1b77?psw=OAMHE0UCFRoREwAFGhYCCR4ZHQ",
        },
        {
            "time": "17:40", "end": "19:15", "week": 2,
            "subject": "История государства и права зарубежных стран",
            "type": "практика",
            "teacher": "Ливенцев Д.В.",
            "link": "https://salutejazz.ru/calls/dy1b77?psw=OAMHE0UCFRoREwAFGhYCCR4ZHQ",
        },
        {
            "time": "19:25", "end": "20:55", "week": 1,
            "subject": "Теория государства и права",
            "type": "лекция",
            "teacher": "Ливенцев Д.В.",
            "link": "https://salutejazz.ru/calls/dy1b77?psw=OAMHE0UCFRoREwAFGhYCCR4ZHQ",
        },
        {
            "time": "19:25", "end": "20:55", "week": 2,
            "subject": "Теория государства и права",
            "type": "практика",
            "teacher": "Ливенцев Д.В.",
            "link": "https://salutejazz.ru/calls/dy1b77?psw=OAMHE0UCFRoREwAFGhYCCR4ZHQ",
        },
    ],
    2: [  # Среда (17:40 — пусто на обеих неделях)
        {
            "time": "19:25", "end": "20:55", "week": 1,
            "subject": "Русский язык и культура речи в профессиональной сфере",
            "type": "лекция",
            "teacher": "Новокрещёнова И.Л.",
            "link": "https://jazz.sber.ru/x5h13j?psw=OBYOBhlRHUMPBgkQRkUKUAAMFA",
        },
        {
            "time": "19:25", "end": "20:55", "week": 2,
            "subject": "Русский язык и культура речи в профессиональной сфере",
            "type": "практика",
            "teacher": "Новокрещёнова И.Л.",
            "link": "https://jazz.sber.ru/x5h13j?psw=OBYOBhlRHUMPBgkQRkUKUAAMFA",
        },
    ],
    3: [  # Четверг
        {
            "time": "17:40", "end": "19:15", "week": 1,
            "subject": "Профессиональная этика юриста и правовые основы противодействия коррупции",
            "type": "лекция",
            "teacher": "Филоненко Н.В.",
            "link": "https://telemost.yandex.ru/j/92797173159722502336974045018521880747",
            "link2": "https://jazz.sber.ru/qbbmyn?psw=OAdQAQAMFxFaF1cXXxgAAlUdSg",
        },
        {
            "time": "17:40", "end": "19:15", "week": 2,
            "subject": "Профессиональная этика юриста и правовые основы противодействия коррупции",
            "type": "практика",
            "teacher": "Филоненко Н.В.",
            "link": "https://telemost.yandex.ru/j/92797173159722502336974045018521880747",
            "link2": "https://jazz.sber.ru/qbbmyn?psw=OAdQAQAMFxFaF1cXXxgAAlUdSg",
        },
        {
            "time": "19:25", "end": "20:55", "week": 0,  # обе недели
            "subject": "Иностранный язык",
            "type": "практика",
            "teacher": "Байдикова Т.В.",
            "link": "https://telemost.yandex.ru/j/07471420914613330116705510203183450119",
        },
    ],
    4: [  # Пятница
        {
            "time": "17:40", "end": "19:15", "week": 1,
            "subject": "Правовое регулирование природопользования",
            "type": "лекция",
            "teacher": "Струков К.В.",
            "link": "https://jazz.sber.ru/dqr3pk?psw=OApaXB8cDgILGl1KQAgZEQQQQA",
        },
        {
            "time": "17:40", "end": "19:15", "week": 2,
            "subject": "Правовое регулирование природопользования",
            "type": "практика",
            "teacher": "Струков К.В.",
            "link": "https://jazz.sber.ru/dqr3pk?psw=OApaXB8cDgILGl1KQAgZEQQQQA",
        },
        {
            "time": "19:25", "end": "20:55", "week": 1,
            "subject": "Региональный избирательный процесс",
            "type": "лекция",
            "teacher": "Глазков Б.Е.",
            "link": "https://salutejazz.ru/1nroly?psw=OERVVR0cDh1cVFJDQggZDlNeTw",
        },
        {
            "time": "19:25", "end": "20:55", "week": 2,
            "subject": "Региональный избирательный процесс",
            "type": "практика",
            "teacher": "Глазков Б.Е.",
            "link": "https://salutejazz.ru/1nroly?psw=OERVVR0cDh1cVFJDQggZDlNeTw",
        },
    ],
}

DAY_NAMES = {
    0: "Понедельник",
    1: "Вторник",
    2: "Среда",
    3: "Четверг",
    4: "Пятница",
    5: "Суббота",
    6: "Воскресенье",
}

NOTIFY_OPTIONS = [5, 10, 15, 30, 60, 120]


# ── Helpers ─────────────────────────────────────────────────────────────────

def get_week_number(d: date) -> int:
    """Return 1 or 2 for the academic week (1 = first week of semester)."""
    days = (d - SEMESTER_START).days
    return 1 if (days // 7) % 2 == 0 else 2


def get_classes_for_date(d: date) -> list[dict]:
    """Get classes scheduled for a specific date."""
    if d < SEMESTER_START or d > SEMESTER_END:
        return []
    weekday = d.weekday()
    if weekday > 4:
        return []
    week = get_week_number(d)
    return [
        c for c in SCHEDULE.get(weekday, [])
        if c["week"] == 0 or c["week"] == week
    ]


def format_class(c: dict) -> str:
    """Format a single class entry."""
    type_icon = "📖" if "лекция" in c["type"] else "📝"
    links = f"<a href=\"{c['link']}\">Подключиться</a>"
    if c.get("link2"):
        links += f"  |  <a href=\"{c['link2']}\">Ссылка 2</a>"
    return (
        f"{type_icon} <b>{c['subject']}</b>\n"
        f"    {c['time']} – {c['end']}  |  {c['teacher']} ({c['type']})\n"
        f"    {links}"
    )


def format_day_schedule(d: date) -> str:
    """Format schedule for a whole day."""
    classes = get_classes_for_date(d)
    week = get_week_number(d)
    day_name = DAY_NAMES[d.weekday()]
    header = f"<b>{day_name}, {d.strftime('%d.%m.%Y')}</b>  (неделя {week})\n"

    if not classes:
        return header + "Пар нет"

    header += f"Пар: <b>{len(classes)}</b>\n"
    return header + "\n" + "\n\n".join(format_class(c) for c in classes)


def format_minutes(mins: int) -> str:
    if mins < 60:
        return f"{mins} мин"
    h = mins // 60
    m = mins % 60
    if m == 0:
        return f"{h} ч"
    return f"{h} ч {m} мин"


# ── Database ────────────────────────────────────────────────────────────────

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            chat_id INTEGER PRIMARY KEY,
            username TEXT DEFAULT '',
            first_name TEXT DEFAULT '',
            notify_minutes TEXT DEFAULT '[60]',
            active INTEGER DEFAULT 1
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sent (
            chat_id INTEGER,
            class_key TEXT,
            notify_min INTEGER,
            sent_date TEXT,
            PRIMARY KEY (chat_id, class_key, notify_min, sent_date)
        )
    """)
    # Migrate: add columns if missing
    cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "username" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN username TEXT DEFAULT ''")
    if "first_name" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN first_name TEXT DEFAULT ''")
    conn.commit()
    conn.close()


def get_user(chat_id: int) -> dict | None:
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT chat_id, notify_minutes, active FROM users WHERE chat_id = ?",
        (chat_id,),
    ).fetchone()
    conn.close()
    if row:
        return {"chat_id": row[0], "notify_minutes": json.loads(row[1]), "active": row[2]}
    return None


def upsert_user(chat_id: int, notify_minutes: list[int] | None = None,
                username: str | None = None, first_name: str | None = None):
    conn = sqlite3.connect(DB_PATH)
    existing = get_user(chat_id)
    if existing is None:
        mins = json.dumps(notify_minutes or [60])
        conn.execute(
            "INSERT INTO users (chat_id, username, first_name, notify_minutes) VALUES (?, ?, ?, ?)",
            (chat_id, username or "", first_name or "", mins),
        )
    else:
        if notify_minutes is not None:
            conn.execute(
                "UPDATE users SET notify_minutes = ? WHERE chat_id = ?",
                (json.dumps(notify_minutes), chat_id),
            )
        if username is not None:
            conn.execute(
                "UPDATE users SET username = ?, first_name = ? WHERE chat_id = ?",
                (username, first_name or "", chat_id),
            )
    conn.commit()
    conn.close()


def get_all_active_users() -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT chat_id, notify_minutes FROM users WHERE active = 1"
    ).fetchall()
    conn.close()
    return [{"chat_id": r[0], "notify_minutes": json.loads(r[1])} for r in rows]


def was_sent(chat_id: int, class_key: str, notify_min: int, d: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT 1 FROM sent WHERE chat_id=? AND class_key=? AND notify_min=? AND sent_date=?",
        (chat_id, class_key, notify_min, d),
    ).fetchone()
    conn.close()
    return row is not None


def mark_sent(chat_id: int, class_key: str, notify_min: int, d: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT OR IGNORE INTO sent VALUES (?, ?, ?, ?)",
        (chat_id, class_key, notify_min, d),
    )
    conn.commit()
    conn.close()


def cleanup_old_sent():
    conn = sqlite3.connect(DB_PATH)
    cutoff = (datetime.now(MSK) - timedelta(days=7)).strftime("%Y-%m-%d")
    conn.execute("DELETE FROM sent WHERE sent_date < ?", (cutoff,))
    conn.commit()
    conn.close()


# ── Bot Commands ────────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user = update.effective_user
    upsert_user(chat_id, username=user.username, first_name=user.first_name)
    await update.message.reply_text(
        "Привет! Я бот расписания курса <b>Ю-4,10-2025-5</b>.\n\n"
        "Буду напоминать о парах и давать ссылки на подключение.\n\n"
        "<b>Команды:</b>\n"
        "/today — расписание на сегодня\n"
        "/tomorrow — расписание на завтра\n"
        "/week — расписание на неделю\n"
        "/notify — настроить уведомления\n"
        "/settings — текущие настройки\n"
        "/exams — зачёты и экзамены\n\n"
        "По умолчанию напоминание приходит за <b>1 час</b> до пары.",
        parse_mode="HTML",
    )


async def cmd_today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    today = datetime.now(MSK).date()
    await update.message.reply_text(
        format_day_schedule(today),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


async def cmd_tomorrow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tomorrow = datetime.now(MSK).date() + timedelta(days=1)
    await update.message.reply_text(
        format_day_schedule(tomorrow),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


async def cmd_week(update: Update, context: ContextTypes.DEFAULT_TYPE):
    today = datetime.now(MSK).date()
    monday = today - timedelta(days=today.weekday())
    parts = []
    for i in range(5):
        d = monday + timedelta(days=i)
        parts.append(format_day_schedule(d))
    await update.message.reply_text(
        "\n\n———————————————\n\n".join(parts),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


async def cmd_notify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user = get_user(chat_id)
    if not user:
        upsert_user(chat_id)
        user = get_user(chat_id)

    current = set(user["notify_minutes"])
    keyboard = _build_notify_keyboard(current)

    await update.message.reply_text(
        "<b>Настройка уведомлений</b>\n\n"
        "Выбери, за сколько до пары напоминать.\n"
        "Можно выбрать несколько:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="HTML",
    )


def _build_notify_keyboard(current: set[int]) -> list[list[InlineKeyboardButton]]:
    buttons = []
    for mins in NOTIFY_OPTIONS:
        check = "+" if mins in current else " "
        label = f"[{check}] {format_minutes(mins)}"
        buttons.append(InlineKeyboardButton(label, callback_data=f"ntf_{mins}"))
    rows = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
    rows.append([InlineKeyboardButton("Готово", callback_data="ntf_done")])
    return rows


async def callback_notify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = query.message.chat_id
    data = query.data

    if data == "ntf_done":
        user = get_user(chat_id)
        mins = sorted(user["notify_minutes"])
        if not mins:
            text = "Уведомления отключены."
        else:
            text = "Уведомления: " + ", ".join(format_minutes(m) for m in mins) + " до пары."
        await query.edit_message_text(text, parse_mode="HTML")
        return

    if data.startswith("ntf_"):
        mins = int(data[4:])
        user = get_user(chat_id)
        current = set(user["notify_minutes"])
        if mins in current:
            current.discard(mins)
        else:
            current.add(mins)
        upsert_user(chat_id, sorted(current))
        keyboard = _build_notify_keyboard(current)
        await query.edit_message_reply_markup(InlineKeyboardMarkup(keyboard))


async def cmd_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user = get_user(chat_id)
    if not user:
        upsert_user(chat_id)
        user = get_user(chat_id)

    mins = sorted(user["notify_minutes"])
    if not mins:
        notify_text = "отключены"
    else:
        notify_text = ", ".join(format_minutes(m) for m in mins) + " до пары"

    today = datetime.now(MSK).date()
    week = get_week_number(today) if SEMESTER_START <= today <= SEMESTER_END else "—"

    await update.message.reply_text(
        f"<b>Настройки</b>\n\n"
        f"Уведомления: {notify_text}\n"
        f"Текущая неделя: {week}\n"
        f"Семестр: 01.03.2026 – 28.07.2026\n"
        f"Сессия: 15.09.2026 – 30.09.2026",
        parse_mode="HTML",
    )


async def cmd_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT chat_id, username, first_name, notify_minutes, active FROM users ORDER BY rowid"
    ).fetchall()
    conn.close()
    if not rows:
        await update.message.reply_text("Пользователей пока нет.")
        return
    lines = [f"<b>Пользователи ({len(rows)}):</b>\n"]
    for i, (chat_id, username, first_name, notify_raw, active) in enumerate(rows, 1):
        mins = json.loads(notify_raw)
        status = "on" if active else "off"
        notify_str = ", ".join(format_minutes(m) for m in sorted(mins)) if mins else "выкл"
        name = f"@{username}" if username else first_name or "—"
        lines.append(f"{i}. {name} (<code>{chat_id}</code>) [{status}] — {notify_str}")
    await update.message.reply_text("\n".join(lines), parse_mode="HTML")


async def cmd_exams(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "<b>Зачёты:</b>\n"
        "- Правовое регулирование природопользования\n"
        "- Региональный избирательный процесс\n"
        "- Иностранный язык\n"
        "- Конституционное право\n"
        "- Юридическая психология\n\n"
        "<b>Зачёт с оценкой:</b>\n"
        "- Русский язык и культура речи в профессиональной сфере\n\n"
        "<b>Экзамены:</b>\n"
        "- История государства и права зарубежных стран\n"
        "- История России\n"
        "- Профессиональная этика юриста и правовые основы противодействия коррупции\n"
        "- Теория государства и права\n\n"
        "<b>Курсовая работа:</b>\n"
        "- Теория государства и права\n\n"
        "Сессия: <b>15.09.2026 – 30.09.2026</b>",
        parse_mode="HTML",
    )


# ── Notification Job ────────────────────────────────────────────────────────

async def check_notifications(context: ContextTypes.DEFAULT_TYPE):
    """Runs every 60 seconds. Sends reminders to users."""
    now = datetime.now(MSK)
    today = now.date()
    today_str = today.strftime("%Y-%m-%d")

    if today < SEMESTER_START or today > SEMESTER_END:
        return
    if today.weekday() > 4:
        return

    classes = get_classes_for_date(today)
    if not classes:
        return

    users = get_all_active_users()
    if not users:
        return

    for cls in classes:
        h, m = map(int, cls["time"].split(":"))
        class_dt = now.replace(hour=h, minute=m, second=0, microsecond=0)
        diff_minutes = (class_dt - now).total_seconds() / 60
        class_key = f"{today_str}_{cls['time']}_{cls['subject']}"

        for user in users:
            # Reminder notifications (user-configured)
            for notify_min in user["notify_minutes"]:
                if notify_min - 0.5 < diff_minutes <= notify_min + 0.5:
                    if was_sent(user["chat_id"], class_key, notify_min, today_str):
                        continue

                    text = (
                        f"<b>Напоминание!</b>\n\n"
                        f"Через <b>{format_minutes(notify_min)}</b> начнётся:\n\n"
                        f"{format_class(cls)}"
                    )
                    try:
                        await context.bot.send_message(
                            chat_id=user["chat_id"],
                            text=text,
                            parse_mode="HTML",
                            disable_web_page_preview=True,
                        )
                        mark_sent(user["chat_id"], class_key, notify_min, today_str)
                    except Exception as e:
                        logger.error("Failed to notify %s: %s", user["chat_id"], e)

            # "Class starting now" notification (always, for all users)
            if -0.5 < diff_minutes <= 0.5:
                if was_sent(user["chat_id"], class_key, 0, today_str):
                    continue

                text = (
                    f"<b>Пара начинается!</b>\n\n"
                    f"{format_class(cls)}"
                )
                try:
                    await context.bot.send_message(
                        chat_id=user["chat_id"],
                        text=text,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
                    mark_sent(user["chat_id"], class_key, 0, today_str)
                except Exception as e:
                    logger.error("Failed to notify %s: %s", user["chat_id"], e)


async def daily_cleanup(context: ContextTypes.DEFAULT_TYPE):
    cleanup_old_sent()


# ── Keep-alive HTTP server ─────────────────────────────────────────────────

class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass  # suppress logs


def _start_health_server():
    server = HTTPServer(("0.0.0.0", PORT), _HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logger.info("Health server on port %s", PORT)


async def _self_ping(context: ContextTypes.DEFAULT_TYPE):
    """Ping own Render URL every 5 min to prevent spin-down."""
    if not RENDER_URL:
        return
    try:
        urlopen(RENDER_URL, timeout=10)
    except Exception:
        pass


# ── Main ────────────────────────────────────────────────────────────────────

def main():
    init_db()
    _start_health_server()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("today", cmd_today))
    app.add_handler(CommandHandler("tomorrow", cmd_tomorrow))
    app.add_handler(CommandHandler("week", cmd_week))
    app.add_handler(CommandHandler("notify", cmd_notify))
    app.add_handler(CommandHandler("settings", cmd_settings))
    app.add_handler(CommandHandler("exams", cmd_exams))
    app.add_handler(CommandHandler("users", cmd_users))
    app.add_handler(CommandHandler("help", cmd_start))
    app.add_handler(CallbackQueryHandler(callback_notify, pattern=r"^ntf_"))

    job_queue = app.job_queue
    job_queue.run_repeating(check_notifications, interval=60, first=10)
    job_queue.run_repeating(_self_ping, interval=300, first=60)
    job_queue.run_daily(daily_cleanup, time=dt_time(3, 0, 0, tzinfo=MSK))

    logger.info("Bot started!")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
