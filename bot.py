import re
import sqlite3
import asyncio
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from mcstatus import JavaServer


# ======================
# CONFIG
# ======================
BOT_TOKEN = "8568094423:AAGhcPqe1Pwx3bv9wc-8F6nplIQlzV8s-lE"  # <-- встав ТІЛЬКИ тут

ADMIN_TG_ID = 892680379
ADMIN_CONTACT = "@skn_kjsb_fksbf_kbkjfb"

SERVER_NAME = "FogWarTs"
SERVER_VERSION = "1.20–1.21.10"
SERVER_IP = "fogwarts.imba.land"  # показуємо тільки після "Я оплатив"
SERVER_QUERY = "202.181.188.46:25856"   # для показу онлайн (пінг)


PASS_PRICE_UAH = 20
PAY_URL = "https://send.monobank.ua/jar/661DRyR7Pc"

DB_PATH = "bot.db"
NICK_RE = re.compile(r"^[A-Za-z0-9_]{3,16}$")

WELCOME_TEXT = (
    f"👋 Вітаємо на {SERVER_NAME}!\n\n"
    "🌿 Ванільне виживання без модів.\n"
    f"🧊 Версія: {SERVER_VERSION}\n\n"
    "Обери дію кнопками нижче 👇"
)

RULES_TEXT = (
    f"📜 Правила сервера {SERVER_NAME}:\n\n"
    "🔹 Заборонено гриферство\n"
    "🔹 Заборонено чити / Xray\n"
    "🔹 Заборонено токсичну поведінку\n"
    "🔹 Заборонено спам\n"
    "🔹 Поважайте інших гравців\n"
)

# ======================
# DATABASE
# ======================
def db_init():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            tg_id INTEGER PRIMARY KEY,
            state TEXT,
            mc_nick TEXT
        )
    """)

    # status: pending / paid_clicked / approved / rejected
    cur.execute("""
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id INTEGER NOT NULL,
            mc_nick TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    con.commit()
    con.close()


def set_user(tg_id: int, state: str = "idle", nick: str | None = None):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()

    cur.execute(
        "INSERT OR IGNORE INTO users (tg_id, state, mc_nick) VALUES (?, ?, ?)",
        (tg_id, "idle", None)
    )
    cur.execute(
        "UPDATE users SET state=?, mc_nick=? WHERE tg_id=?",
        (state, nick, tg_id)
    )
    con.commit()
    con.close()


def get_user(tg_id: int):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT tg_id, state, mc_nick FROM users WHERE tg_id=?", (tg_id,))
    row = cur.fetchone()
    con.close()
    return row


def new_request(tg_id: int, nick: str) -> int:
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    now = datetime.utcnow().isoformat()

    cur.execute(
        "INSERT INTO requests (tg_id, mc_nick, status, created_at, updated_at) VALUES (?, ?, 'pending', ?, ?)",
        (tg_id, nick, now, now)
    )
    req_id = cur.lastrowid
    con.commit()
    con.close()
    return req_id


def get_request(req_id: int):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT id, tg_id, mc_nick, status, created_at, updated_at FROM requests WHERE id=?", (req_id,))
    row = cur.fetchone()
    con.close()
    return row


def get_last_request_by_user(tg_id: int):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("""
        SELECT id, tg_id, mc_nick, status, created_at, updated_at
        FROM requests
        WHERE tg_id=?
        ORDER BY id DESC
        LIMIT 1
    """, (tg_id,))
    row = cur.fetchone()
    con.close()
    return row


def update_request_status(req_id: int, status: str):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    now = datetime.utcnow().isoformat()
    cur.execute("UPDATE requests SET status=?, updated_at=? WHERE id=?", (status, now, req_id))
    con.commit()
    con.close()


async def get_online_count(host: str):
    if ":" in host:
        h, p = host.split(":", 1)
        server = JavaServer(h, int(p))
    else:
        server = JavaServer(host)

    def _ping():
        status = server.status()
        return status.players.online, status.players.max

    return await asyncio.to_thread(_ping)


# ======================
# KEYBOARDS (INLINE)
# ======================
def kb_home():
    kb = InlineKeyboardBuilder()
    kb.button(text="🧾 Подати заявку", callback_data="apply")
    kb.button(text="📊 Статус заявки", callback_data="status")
    kb.button(text="📜 Правила", callback_data="rules")
    kb.button(text="ℹ️ Інфо про сервер", callback_data="info")
    kb.button(text="👨‍💻 Зв’язок з адміном", callback_data="admin")
    kb.adjust(1)
    return kb.as_markup()


def kb_back_home():
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ Назад", callback_data="home")
    kb.adjust(1)
    return kb.as_markup()


def kb_payment(req_id: int):
    kb = InlineKeyboardBuilder()
    kb.button(text=f"🔗 Відкрити банку Monobank ({PASS_PRICE_UAH} грн)", url=PAY_URL)
    kb.button(text="✅ Я оплатив", callback_data=f"paid:{req_id}")
    kb.button(text="⬅️ Назад", callback_data="home")
    kb.adjust(1)
    return kb.as_markup()


def kb_admin_decision(req_id: int):
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Підтвердити", callback_data=f"adm_ok:{req_id}")
    kb.button(text="❌ Відхилити", callback_data=f"adm_no:{req_id}")
    kb.adjust(2)
    return kb.as_markup()


# ======================
# HELPERS
# ======================
def tg_who(u) -> str:
    if u.username:
        return f"@{u.username}"
    name = (u.full_name or "").strip()
    return name if name else "unknown"


def status_text(status: str) -> str:
    return {
        "pending": "🕓 Створено (чекає оплати)",
        "paid_clicked": "💰 Оплата підтверджена кнопкою (чекає перевірки адміна)",
        "approved": "✅ Підтверджено (додадуть/додано в whitelist)",
        "rejected": "❌ Відхилено",
    }.get(status, f"ℹ️ {status}")


# ======================
# BOT
# ======================
async def safe_answer(c: CallbackQuery, text: str = ""):
    """
    В aiogram інколи вилітає: query is too old...
    Тому callback-answer робимо без крашу.
    """
    try:
        await c.answer(text)
    except Exception:
        pass


async def main():
    if not BOT_TOKEN or BOT_TOKEN == "PASTE_YOUR_TOKEN_HERE":
        raise RuntimeError("❌ Встав токен у BOT_TOKEN зверху у файлі.")

    db_init()

    bot = Bot(
        BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher()

    async def show_home(target: Message | CallbackQuery):
        if isinstance(target, Message):
            await target.answer(WELCOME_TEXT, reply_markup=kb_home())
        else:
            try:
                await target.message.edit_text(WELCOME_TEXT, reply_markup=kb_home())
            except Exception:
                await target.message.answer(WELCOME_TEXT, reply_markup=kb_home())
            await safe_answer(target)

    # ---------------- START / HOME ----------------
    @dp.message(CommandStart())
    async def start(m: Message):
        set_user(m.from_user.id, "idle", None)
        await show_home(m)

    @dp.callback_query(F.data == "home")
    async def home(c: CallbackQuery):
        await show_home(c)

    # ---------------- RULES ----------------
    @dp.callback_query(F.data == "rules")
    async def rules(c: CallbackQuery):
        try:
            await c.message.edit_text(RULES_TEXT, reply_markup=kb_back_home())
        except Exception:
            await c.message.answer(RULES_TEXT, reply_markup=kb_back_home())
        await safe_answer(c)

    # ---------------- ADMIN ----------------
    @dp.callback_query(F.data == "admin")
    async def admin(c: CallbackQuery):
        text = (
            f"👨‍💻 Адмін: {ADMIN_CONTACT}\n\n"
            "Якщо оплатив і тебе ще не додали — напиши адміну."
        )
        try:
            await c.message.edit_text(text, reply_markup=kb_back_home())
        except Exception:
            await c.message.answer(text, reply_markup=kb_back_home())
        await safe_answer(c)

    # ---------------- INFO (ONLINE) ----------------
    @dp.callback_query(F.data == "info")
    async def info(c: CallbackQuery):
        try:
            online, maxp = await get_online_count(SERVER_QUERY)
            text = (
                f"🏰 {SERVER_NAME}\n"
                f"🧊 Версія: {SERVER_VERSION}\n"
                f"🟢 Онлайн зараз: {online}/{maxp}"
            )
        except Exception:
            text = (
                f"🏰 {SERVER_NAME}\n"
                f"🧊 Версія: {SERVER_VERSION}\n"
                "🔴 Сервер зараз не відповідає"
            )

        try:
            await c.message.edit_text(text, reply_markup=kb_back_home())
        except Exception:
            await c.message.answer(text, reply_markup=kb_back_home())

        await safe_answer(c)

    # ---------------- APPLY ----------------
    @dp.callback_query(F.data == "apply")
    async def apply(c: CallbackQuery):
        set_user(c.from_user.id, "await_nick", None)
        try:
            await c.message.edit_text("✍️ Введи свій Minecraft-нік:", reply_markup=kb_back_home())
        except Exception:
            await c.message.answer("✍️ Введи свій Minecraft-нік:", reply_markup=kb_back_home())
        await safe_answer(c)

    # ---------------- STATUS ----------------
    @dp.callback_query(F.data == "status")
    async def status(c: CallbackQuery):
        req = get_last_request_by_user(c.from_user.id)
        if not req:
            text = "ℹ️ У тебе ще немає заявки. Натисни «Подати заявку»."
        else:
            req_id, _, mc_nick, st, created_at, updated_at = req
            text = (
                f"📊 <b>Статус заявки</b>\n\n"
                f"🧑‍💻 MC-нік: <b>{mc_nick}</b>\n"
                f"📄 Request ID: <code>{req_id}</code>\n"
                f"{status_text(st)}\n\n"
                f"🕒 Створено: {created_at}\n"
                f"🔁 Оновлено: {updated_at}"
            )

        try:
            await c.message.edit_text(text, reply_markup=kb_back_home())
        except Exception:
            await c.message.answer(text, reply_markup=kb_back_home())
        await safe_answer(c)

    # ---------------- TEXT (NICK INPUT) ----------------
    @dp.message()
    async def on_text(m: Message):
        user = get_user(m.from_user.id)
        if not user:
            set_user(m.from_user.id, "idle", None)
            return

        _, state, _ = user
        if state != "await_nick":
            return

        nick = (m.text or "").strip()
        if not NICK_RE.match(nick):
            await m.answer("❌ Невірний нік (3–16 символів, A–Z 0–9 _). Спробуй ще раз.")
            return

        set_user(m.from_user.id, "idle", nick)
        req_id = new_request(m.from_user.id, nick)

        await m.answer(
            f"✅ Нік: <b>{nick}</b>\n\n"
            f"1) Натисни «🔗 Відкрити банку Monobank»\n"
            f"2) Оплати <b>{PASS_PRICE_UAH} грн</b>\n"
            "3) Після оплати натисни «✅ Я оплатив»\n\n"
            "❗ IP сервера з’явиться після натискання «Я оплатив».",
            reply_markup=kb_payment(req_id)
        )

    # ---------------- PAID ----------------
    @dp.callback_query(F.data.startswith("paid:"))
    async def paid(c: CallbackQuery):
        req_id = int(c.data.split(":", 1)[1])

        req = get_request(req_id)
        if not req:
            await safe_answer(c, "Заявку не знайдено.")
            return

        _, tg_id, mc_nick, st, _, _ = req
        if tg_id != c.from_user.id:
            await safe_answer(c, "Це не твоя заявка.")
            return

        update_request_status(req_id, "paid_clicked")

        text_user = (
            "✅ <b>Дякую!</b>\n"
            "Адмін перевірить оплату і додасть тебе у whitelist.\n\n"
            f"🌐 <b>IP сервера:</b> <code>{SERVER_IP}</code>\n"
            f"🧊 <b>Версія:</b> {SERVER_VERSION}\n\n"
            "Якщо зараз не пускає — whitelist ще не оновили."
        )
        try:
            await c.message.edit_text(text_user, reply_markup=kb_home())
        except Exception:
            await c.message.answer(text_user, reply_markup=kb_home())

        who = tg_who(c.from_user)
        admin_text = (
            "💰 <b>Натиснув «Я оплатив»</b>\n"
            f"🧑‍💻 MC-нік: <b>{mc_nick}</b>\n"
            f"👤 TG: {who}\n"
            f"🆔 TG ID: <code>{c.from_user.id}</code>\n"
            f"📄 Request ID: <code>{req_id}</code>\n\n"
            "👉 Перевір Monobank і натисни рішення нижче."
        )
        await bot.send_message(ADMIN_TG_ID, admin_text, reply_markup=kb_admin_decision(req_id))

        await safe_answer(c)

    # ---------------- ADMIN OK ----------------
    @dp.callback_query(F.data.startswith("adm_ok:"))
    async def admin_ok(c: CallbackQuery):
        if c.from_user.id != ADMIN_TG_ID:
            await safe_answer(c, "Нема доступу.")
            return

        req_id = int(c.data.split(":", 1)[1])
        req = get_request(req_id)
        if not req:
            await safe_answer(c, "Заявку не знайдено.")
            return

        _, tg_id, mc_nick, st, _, _ = req
        update_request_status(req_id, "approved")

        try:
            await bot.send_message(
                tg_id,
                "✅ <b>Оплату підтверджено!</b>\n"
                f"Тебе додадуть/додано у whitelist.\n\n"
                f"🌐 <b>IP:</b> <code>{SERVER_IP}</code>\n"
                f"🧑‍💻 <b>Нік:</b> <b>{mc_nick}</b>\n"
                f"🧊 <b>Версія:</b> {SERVER_VERSION}"
            )
        except Exception:
            pass

        try:
            await c.message.edit_text(c.message.html_text + "\n\n✅ <b>ПІДТВЕРДЖЕНО</b>")
        except Exception:
            pass

        await safe_answer(c, "Підтверджено")

    # ---------------- ADMIN NO ----------------
    @dp.callback_query(F.data.startswith("adm_no:"))
    async def admin_no(c: CallbackQuery):
        if c.from_user.id != ADMIN_TG_ID:
            await safe_answer(c, "Нема доступу.")
            return

        req_id = int(c.data.split(":", 1)[1])
        req = get_request(req_id)
        if not req:
            await safe_answer(c, "Заявку не знайдено.")
            return

        _, tg_id, mc_nick, st, _, _ = req
        update_request_status(req_id, "rejected")

        try:
            await bot.send_message(
                tg_id,
                "❌ <b>Заявку відхилено</b>\n"
                "Якщо ти справді оплатив — напиши адміну та прикріпи скрін/деталі.\n\n"
                f"👨‍💻 Адмін: {ADMIN_CONTACT}\n"
                f"🧑‍💻 MC-нік: <b>{mc_nick}</b>"
            )
        except Exception:
            pass

        try:
            await c.message.edit_text(c.message.html_text + "\n\n❌ <b>ВІДХИЛЕНО</b>")
        except Exception:
            pass

        await safe_answer(c, "Відхилено")

    print("✅ Bot started")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
