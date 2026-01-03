import re
import sqlite3
import asyncio
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart
from aiogram.utils.keyboard import InlineKeyboardBuilder

# ======================
# CONFIG
# ======================
BOT_TOKEN = "8568094423:AAGhcPqe1Pwx3bv9wc-8F6nplIQlzV8s-lE"  # <-- токен тільки тут

ADMIN_TG_ID = 892680379
ADMIN_CONTACT = "@skn_kjsb_fksbf_kbkjfb"

SERVER_NAME = "FogWarTs"
SERVER_VERSION = "1.20–1.21.10"
SERVER_IP = "fogwarts.imba.land"  # показуємо тільки після "Я оплатив"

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
    cur.execute("""
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id INTEGER NOT NULL,
            mc_nick TEXT NOT NULL,
            status TEXT NOT NULL,        -- pending / pay_clicked / paid_clicked
            created_at TEXT NOT NULL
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

    cur.execute(
        "INSERT INTO requests (tg_id, mc_nick, status, created_at) VALUES (?, ?, 'pending', ?)",
        (tg_id, nick, datetime.utcnow().isoformat())
    )
    req_id = cur.lastrowid

    con.commit()
    con.close()
    return req_id


def get_request(req_id: int):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT id, tg_id, mc_nick, status, created_at FROM requests WHERE id=?", (req_id,))
    row = cur.fetchone()
    con.close()
    return row  # (id, tg_id, mc_nick, status, created_at) or None


def update_request_status(req_id: int, status: str):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("UPDATE requests SET status=? WHERE id=?", (status, req_id))
    con.commit()
    con.close()


# ======================
# KEYBOARDS (INLINE)
# ======================
def kb_home():
    kb = InlineKeyboardBuilder()
    kb.button(text="🧾 Подати заявку", callback_data="apply")
    kb.button(text="📜 Правила", callback_data="rules")
    kb.button(text="👨‍💻 Зв’язок з адміном", callback_data="admin")
    kb.adjust(1)
    return kb.as_markup()


def kb_back_home():
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ Назад", callback_data="home")
    kb.adjust(1)
    return kb.as_markup()


def kb_payment(req_id: int):
    # ВАЖЛИВО: "Оплатити" має бути callback, бо url-кнопку бот НЕ бачить
    kb = InlineKeyboardBuilder()
    kb.button(text=f"💳 Оплатити {PASS_PRICE_UAH} грн", callback_data=f"pay:{req_id}")
    kb.button(text="⬅️ Назад", callback_data="home")
    kb.adjust(1)
    return kb.as_markup()


def kb_open_bank(req_id: int):
    kb = InlineKeyboardBuilder()
    kb.button(text="🔗 Відкрити банку Monobank", url=PAY_URL)
    kb.button(text="✅ Я оплатив", callback_data=f"paid:{req_id}")
    kb.adjust(1)
    return kb.as_markup()


# ======================
# BOT
# ======================
async def main():
    if not BOT_TOKEN or BOT_TOKEN == "PASTE_YOUR_TOKEN_HERE":
        raise RuntimeError("❌ Встав токен у BOT_TOKEN зверху у файлі.")

    db_init()
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher()

    async def show_home_cb(c: CallbackQuery):
        try:
            await c.message.edit_text(WELCOME_TEXT, reply_markup=kb_home())
        except Exception:
            await c.message.answer(WELCOME_TEXT, reply_markup=kb_home())
        await c.answer()

    @dp.message(CommandStart())
    async def start(m: Message):
        set_user(m.from_user.id, "idle", None)
        await m.answer(WELCOME_TEXT, reply_markup=kb_home())

    @dp.callback_query(F.data == "home")
    async def home(c: CallbackQuery):
        await show_home_cb(c)

    @dp.callback_query(F.data == "rules")
    async def rules(c: CallbackQuery):
        try:
            await c.message.edit_text(RULES_TEXT, reply_markup=kb_back_home())
        except Exception:
            await c.message.answer(RULES_TEXT, reply_markup=kb_back_home())
        await c.answer()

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
        await c.answer()

    @dp.callback_query(F.data == "apply")
    async def apply(c: CallbackQuery):
        set_user(c.from_user.id, "await_nick", None)
        try:
            await c.message.edit_text("✍️ Введи свій Minecraft-нік:", reply_markup=kb_back_home())
        except Exception:
            await c.message.answer("✍️ Введи свій Minecraft-нік:", reply_markup=kb_back_home())
        await c.answer()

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
            f"✅ Нік: {nick}\n\n"
            f"1) Натисни «Оплатити {PASS_PRICE_UAH} грн»\n"
            "2) Після оплати натисни «✅ Я оплатив»\n\n"
            "❗ IP сервера з’явиться після натискання «Я оплатив».",
            reply_markup=kb_payment(req_id)
        )

        who = f"@{m.from_user.username}" if m.from_user.username else (m.from_user.full_name or "unknown")
        await bot.send_message(
            ADMIN_TG_ID,
            f"🧾 Нова заявка на {SERVER_NAME}\n"
            f"🧑‍💻 MC-нік: {nick}\n"
            f"👤 TG: {who}\n"
            f"🆔 TG ID: {m.from_user.id}\n"
            f"📄 Request ID: {req_id}\n"
            f"💳 Банка: {PAY_URL}"
        )

    # ---------- НАТИСНУВ "ОПЛАТИТИ" ----------
    @dp.callback_query(F.data.startswith("pay:"))
    async def pay_clicked(c: CallbackQuery):
        req_id = int(c.data.split(":", 1)[1])

        req = get_request(req_id)
        if not req:
            await c.answer("Заявку не знайдено.", show_alert=True)
            return

        _, tg_id, mc_nick, status, _ = req
        if tg_id != c.from_user.id:
            await c.answer("Це не твоя заявка.", show_alert=True)
            return

        update_request_status(req_id, "pay_clicked")

        # Юзеру — лінк на банку + кнопка "Відкрити банку"
        await c.message.answer(
            f"💳 Оплата {PASS_PRICE_UAH} грн:\n{PAY_URL}\n\n"
            "Після оплати натисни «✅ Я оплатив».",
            reply_markup=kb_open_bank(req_id)
        )

        # Адміну — хто натиснув оплатити + MC-нік
        who = f"@{c.from_user.username}" if c.from_user.username else (c.from_user.full_name or "unknown")
        await bot.send_message(
            ADMIN_TG_ID,
            "🟡 Натиснув «Оплатити»\n"
            f"🧑‍💻 MC-нік: {mc_nick}\n"
            f"👤 TG: {who}\n"
            f"🆔 TG ID: {c.from_user.id}\n"
            f"📄 Request ID: {req_id}"
        )

        await c.answer()

    # ---------- НАТИСНУВ "Я ОПЛАТИВ" ----------
    @dp.callback_query(F.data.startswith("paid:"))
    async def paid(c: CallbackQuery):
        req_id = int(c.data.split(":", 1)[1])

        req = get_request(req_id)
        if not req:
            await c.answer("Заявку не знайдено.", show_alert=True)
            return

        _, tg_id, mc_nick, status, _ = req
        if tg_id != c.from_user.id:
            await c.answer("Це не твоя заявка.", show_alert=True)
            return

        update_request_status(req_id, "paid_clicked")

        # Юзеру — показуємо IP тільки тут
        text_user = (
            "✅ Дякую! Якщо ти оплатив — адмін перевірить і додасть у whitelist.\n\n"
            f"🌐 IP сервера: `{SERVER_IP}`\n"
            f"🧊 Версія: {SERVER_VERSION}\n\n"
            "Якщо не пускає — whitelist ще не оновили."
        )
        try:
            await c.message.edit_text(text_user, reply_markup=kb_home())
        except Exception:
            await c.message.answer(text_user, reply_markup=kb_home())

        # Адміну — хто натиснув "я оплатив" + MC-нік
        who = f"@{c.from_user.username}" if c.from_user.username else (c.from_user.full_name or "unknown")
        await bot.send_message(
            ADMIN_TG_ID,
            "💰 Натиснув «Я оплатив»\n"
            f"🧑‍💻 MC-нік: {mc_nick}\n"
            f"👤 TG: {who}\n"
            f"🆔 TG ID: {c.from_user.id}\n"
            f"📄 Request ID: {req_id}\n\n"
            "👉 Перевір Monobank і додай у whitelist."
        )

        await c.answer()

    print("✅ Bot started")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
