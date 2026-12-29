"""ربات نوبت‌دهی اکستنشن مژه titi.extention

نصب:  pip install "python-telegram-bot>=21,<23" jdatetime tzdata
اجرا: python titi_booking_bot.py
"""
import logging
import os
import re
import sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import jdatetime
from telegram import (InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton,
                      ReplyKeyboardMarkup, ReplyKeyboardRemove, Update)
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler,
                          ContextTypes, ConversationHandler, MessageHandler, filters)

# ---------- تنظیمات ----------
TOKEN = os.getenv("BOT_TOKEN", "9087080214:AAHsRs8bbWlmuyAkfCQAwdphrKbXC0ph1UU")
ADMIN_ID = 8642302267  # آیدی عددی مالک: در ربات /id را بزنید و عدد را اینجا بگذارید
LIST_BUTTON = "📋 نوبت‌ها"
BOOK_BUTTON = "💅 نوبت‌دهی"
PRICE_BUTTON = "💰 لیست قیمت‌ها"
INFO_BUTTON = "📖 توضیحات خدمات"
INSTA_BUTTON = "📸 اینستاگرام"
PHONE_BUTTON = "📞 شماره تماس"
MENU = ReplyKeyboardMarkup(
    [[BOOK_BUTTON, PRICE_BUTTON], [INFO_BUTTON], [INSTA_BUTTON, PHONE_BUTTON]],
    resize_keyboard=True)

INSTAGRAM_URL = "https://www.instagram.com/titi.extension2025"
SALON_PHONE = "09193829633"

DESCRIPTIONS = """📖✨ توضیحات خدمات ✨📖

🌿 کلاسیک: روی هر مژه طبیعی یک تار وصل می‌شود؛ ساده و طبیعی.

⚡ اسپایک: دسته‌های نوک‌تیز بین مژه‌ها؛ ظاهر مشخص و خیس‌مانند.

🌸 هیبریدی: ترکیب کلاسیک و والیوم؛ پرتر از کلاسیک با بافت طبیعی.

☁️ والیوم: روی هر مژه طبیعی یک دسته چندتایی از تارهای نازک؛ پر و نرم.

🖤 مگاوالیوم: دسته‌هایی با تارهای بیشتر و نازک‌تر؛ بسیار پرپشت و مشکی.

🐱 خط چشمی: مژه‌ها به سمت گوشه بیرونی بلندتر می‌شوند و چشم کشیده‌تر دیده می‌شود.

💫 لش لایت: سبک و ظریف، برای ظاهری روشن و مرتب.

🪶 میست لش: بافت پَرمانند و درهم با طول‌های مختلف؛ نرم و فانتزی.

👼 آنجل: دسته‌های ظریف و بلندتر بین مژه‌ها؛ حالت فرشته‌ای و لطیف.

🌈 مژه رنگی: اضافه کردن تارهای رنگی به مدل انتخابی.

🔧 ترمیم: پر کردن جاهای خالی و مرتب کردن اکستنشن قبلی.

🛠️ ترمیم مگاوالیوم و مگااسپایک: ترمیم مخصوص مدل‌های پرپشت."""

# (نام خدمت، قیمت) — برای تغییر قیمت‌ها همین‌جا را ویرایش کنید
SERVICES = [
    ("اکستنشن کلاسیک", "۸۰۰"),
    ("اکستنشن اسپایک", "۸۰۰"),
    ("اکستنشن هیبریدی", "۹۰۰"),
    ("اکستنشن والیوم", "۹۰۰"),
    ("اکستنشن مگاوالیوم", "۱/۰۰۰"),
    ("اکستنشن خط چشمی", "۱/۲۰۰"),
    ("اکستنشن لش لایت", "۱/۵۰۰"),
    ("اکستنشن میست لش", "۱/۵۰۰"),
    ("اکستنشن آنجل", "۱/۵۰۰"),
    ("ترمیم", "۶۰۰"),
    ("ترمیم مگاوالیوم و مگااسپایک", "۷۰۰"),
]
# ایموجی هر خدمت، به همان ترتیب SERVICES (اگر خدمتی اضافه کردید، اینجا هم اضافه کنید)
ICONS = ["🌿", "⚡", "🌸", "☁️", "🖤", "🐱", "💫", "🪶", "👼", "🔧", "🛠️"]
COLOR_PRICE = "۱۰۰"  # هزینه اضافه مژه رنگی
TZ = ZoneInfo("Asia/Tehran")
SLOTS = ["09:00", "10:30", "12:00", "13:30"]  # هر نوبت ۱.۵ ساعت، تا ۱۵:۰۰
DAYS_AHEAD = 14
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bookings.db")

SERVICE, COLOR, NAME, PHONE, DAY, SLOT = range(6)
WEEKDAYS = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]


# ---------- دیتابیس ----------
def query(sql, args=()):
    con = sqlite3.connect(DB)
    try:
        with con:
            return con.execute(sql, args).fetchall()
    finally:
        con.close()


def init_db():
    query("""CREATE TABLE IF NOT EXISTS bookings(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        day TEXT, time TEXT, name TEXT, phone TEXT, user_id INTEGER,
        UNIQUE(day, time))""")
    # اضافه کردن ستون خدمت به دیتابیس نسخه قبلی
    if "service" not in [c[1] for c in query("PRAGMA table_info(bookings)")]:
        query("ALTER TABLE bookings ADD COLUMN service TEXT DEFAULT '-'")


# ---------- تاریخ و ساعت ----------
def now():
    return datetime.now(TZ)


def label(day):
    """'2027-01-02' -> 'شنبه 1405/10/12'"""
    d = datetime.strptime(day, "%Y-%m-%d").date()
    j = jdatetime.date.fromgregorian(date=d)
    return f"{WEEKDAYS[d.weekday()]} {j.year}/{j.month:02d}/{j.day:02d}"


def free_slots(day):
    current = now()
    if datetime.strptime(day, "%Y-%m-%d").weekday() == 4:  # جمعه
        return []
    taken = {r[0] for r in query("SELECT time FROM bookings WHERE day=?", (day,))}
    stamp = current.strftime("%Y-%m-%d %H:%M")
    return [t for t in SLOTS if t not in taken and f"{day} {t}" > stamp]


def day_keyboard():
    buttons = []
    for i in range(DAYS_AHEAD):
        day = (now() + timedelta(days=i)).strftime("%Y-%m-%d")
        if free_slots(day):
            buttons.append([InlineKeyboardButton(f"🗓️ {label(day)}",
                                                 callback_data=f"d:{day}")])
    return InlineKeyboardMarkup(buttons) if buttons else None


def cancel_button(booking_id):
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("❌ لغو نوبت", callback_data=f"x:{booking_id}")]])


# ---------- مراحل گرفتن نوبت ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    if update.effective_user.id == ADMIN_ID:
        await update.message.reply_text(
            "سلام مالک عزیز 👑🌸\nبرای دیدن نوبت‌ها دکمه «📋 نوبت‌ها» را بزنید.",
            reply_markup=ReplyKeyboardMarkup([[LIST_BUTTON]], resize_keyboard=True))
        return ConversationHandler.END
    today = label(now().strftime("%Y-%m-%d"))
    await update.message.reply_text(
        "سلام گلم 🌸✨\n"
        "به TiTi.Extension خیلی خوش اومدی 💖🎀\n"
        f"📅 امروز {today}\n\n"
        "یکی از دکمه‌های زیر رو انتخاب کن 👇\n\n"
        "💅 نوبت‌دهی\n"
        "💰 لیست قیمت‌ها\n"
        "📖 توضیحات خدمات\n"
        "📸 اینستاگرام\n"
        "📞 شماره تماس",
        reply_markup=MENU)
    return ConversationHandler.END


async def price_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lines = [f"{icon} {name}: {price}" for icon, (name, price) in zip(ICONS, SERVICES)]
    lines.append(f"🌈 مژه رنگی: {COLOR_PRICE}+")
    await update.message.reply_text(
        "💰✨ لیست قیمت‌ها ✨💰\n\n" + "\n".join(lines) +
        "\n\n💖 برای رزرو، دکمه «💅 نوبت‌دهی» رو بزن")


async def descriptions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(DESCRIPTIONS)


async def instagram(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📸 نمونه‌کارهای خوشگلمون رو اینجا ببین 😍\ntiti.extension2025",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("📸 رفتن به پیج", url=INSTAGRAM_URL)]]))


async def contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"📞 شماره تماس:\n{SALON_PHONE}\n\n💌 خوشحال می‌شیم صداتو بشنویم")


async def book(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    buttons = [[InlineKeyboardButton(f"{ICONS[i]} {name} - {price}", callback_data=f"v:{i}")]
               for i, (name, price) in enumerate(SERVICES)]
    await update.message.reply_text("کدوم خدمت رو می‌خوای؟ 😍👇",
                                    reply_markup=InlineKeyboardMarkup(buttons))
    return SERVICE


async def pick_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    name, price = SERVICES[int(q.data[2:])]
    context.user_data["service"] = f"{name} ({price})"
    if name.startswith("ترمیم"):
        return await ask_name(q, context)
    buttons = [[InlineKeyboardButton(f"🌈 بله، رنگی (+{COLOR_PRICE})", callback_data="c:1")],
               [InlineKeyboardButton("🖤 نه، مشکی", callback_data="c:0")]]
    await q.edit_message_text("مژه رنگی هم می‌خوای؟ 🎨✨",
                              reply_markup=InlineKeyboardMarkup(buttons))
    return COLOR


async def pick_color(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if q.data == "c:1":
        context.user_data["service"] += f" + مژه رنگی ({COLOR_PRICE}+)"
    return await ask_name(q, context)


async def ask_name(q, context):
    await q.edit_message_text(f"💖 انتخابت: {context.user_data['service']}\n\n"
                              "✍️ اسم و فامیلیت رو بنویس:")
    return NAME


async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.strip()
    if not 2 <= len(name) <= 50:
        await update.message.reply_text("🙈 لطفاً نام را درست وارد کنید.")
        return NAME
    context.user_data["name"] = name
    keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton("📱 ارسال شماره من", request_contact=True)]],
        resize_keyboard=True, one_time_keyboard=True)
    await update.message.reply_text(
        "📱 شماره تماس خود را بنویسید یا دکمه زیر را بزنید 👇", reply_markup=keyboard)
    return PHONE


async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    raw = msg.contact.phone_number if msg.contact else msg.text
    # تبدیل ارقام فارسی و عربی به انگلیسی
    table = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "0123456789" * 2)
    phone = re.sub(r"[\s\-()]", "", raw.translate(table))
    if not re.fullmatch(r"\+?[0-9]{10,15}", phone):
        await msg.reply_text("⚠️ شماره درست نیست. مثال: 09123456789")
        return PHONE
    context.user_data["phone"] = phone
    await msg.reply_text("شماره ثبت شد ✅🌸", reply_markup=MENU)
    keyboard = day_keyboard()
    if not keyboard:
        await msg.reply_text("😔 فعلاً نوبت خالی نداریم. بعداً دوباره دکمه «💅 نوبت‌دهی» را بزنید.")
        return ConversationHandler.END
    await msg.reply_text("📅 روز مورد نظر را انتخاب کنید 👇", reply_markup=keyboard)
    return DAY


async def pick_day(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    day = q.data[2:]
    slots = free_slots(day)
    if not slots:
        await q.edit_message_text("🙈 این روز پر شده. روز دیگری انتخاب کنید 👇",
                                  reply_markup=day_keyboard())
        return DAY
    context.user_data["day"] = day
    buttons = [[InlineKeyboardButton(f"🕘 {t}", callback_data=f"s:{t}")] for t in slots]
    buttons.append([InlineKeyboardButton("↩️ برگشت", callback_data="back")])
    await q.edit_message_text(f"⏰ ساعت‌های خالی {label(day)}:",
                              reply_markup=InlineKeyboardMarkup(buttons))
    return SLOT


async def back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    await q.edit_message_text("📅 روز مورد نظر را انتخاب کنید 👇",
                              reply_markup=day_keyboard())
    return DAY


async def pick_slot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data, time = context.user_data, q.data[2:]
    day = data["day"]
    try:
        if time not in free_slots(day):
            raise sqlite3.IntegrityError
        query("INSERT INTO bookings(day,time,name,phone,user_id,service) VALUES(?,?,?,?,?,?)",
              (day, time, data["name"], data["phone"], q.from_user.id, data["service"]))
    except sqlite3.IntegrityError:
        await q.edit_message_text("😅 این ساعت همین الان گرفته شد. روز را دوباره انتخاب کنید 👇",
                                  reply_markup=day_keyboard())
        return DAY
    booking_id = query("SELECT id FROM bookings WHERE day=? AND time=?", (day, time))[0][0]
    details = (f"👤 {data['name']}\n📱 {data['phone']}\n"
               f"📅 {label(day)}\n🕘 ساعت {time}\n💅 {data['service']}")
    await q.edit_message_text(
        f"🎉 نوبت شما ثبت شد ✅\n\n{details}\n\n💖 منتظر دیدنت هستیم 🌸",
        reply_markup=cancel_button(booking_id))
    if ADMIN_ID:
        try:
            await context.bot.send_message(ADMIN_ID, f"🔔 نوبت جدید 🎉\n\n{details}",
                                           reply_markup=cancel_button(booking_id))
        except Exception:
            logging.exception("ارسال پیام به مدیر ناموفق بود")
    return ConversationHandler.END


# ---------- لغو، لیست و آیدی ----------
async def cancel_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    booking_id = int(q.data[2:])
    rows = query("SELECT day,time,name,user_id FROM bookings WHERE id=?", (booking_id,))
    if not rows or q.from_user.id not in (rows[0][3], ADMIN_ID):
        await q.answer("🔍 این نوبت پیدا نشد.", show_alert=True)
        return
    day, time, name, user_id = rows[0]
    query("DELETE FROM bookings WHERE id=?", (booking_id,))
    await q.answer()
    text = f"❌ نوبت {name}، {label(day)} ساعت {time} لغو شد."
    await q.edit_message_text(text)
    other = user_id if q.from_user.id == ADMIN_ID else ADMIN_ID
    if other and other != q.from_user.id:
        try:
            await context.bot.send_message(other, text)
        except Exception:
            logging.exception("اطلاع‌رسانی لغو ناموفق بود")


async def list_bookings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    rows = query("SELECT id,day,time,name,phone,service FROM bookings WHERE day>=? ORDER BY day,time",
                 (now().strftime("%Y-%m-%d"),))
    if not rows:
        await update.message.reply_text("📭 نوبتی ثبت نشده.")
    for booking_id, day, time, name, phone, service in rows:
        await update.message.reply_text(
            f"📅 {label(day)} - 🕘 {time}\n👤 {name}\n📱 {phone}\n💅 {service}",
            reply_markup=cancel_button(booking_id))


async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(str(update.effective_user.id))


async def expired(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.callback_query.answer("⌛ این دکمه قدیمی است. /start را بزنید.",
                                       show_alert=True)


def main():
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # توکن در لاگ چاپ نشود
    init_db()
    app = Application.builder().token(TOKEN).build()
    private = filters.ChatType.PRIVATE
    text = filters.TEXT & ~filters.COMMAND & private
    app.add_handler(CommandHandler("list", list_bookings, filters=private))
    app.add_handler(MessageHandler(filters.Text([LIST_BUTTON]) & private, list_bookings))
    app.add_handler(MessageHandler(filters.Text([PRICE_BUTTON]) & private, price_list))
    for button, handler in ((INFO_BUTTON, descriptions), (INSTA_BUTTON, instagram),
                            (PHONE_BUTTON, contact)):
        app.add_handler(MessageHandler(filters.Text([button]) & private, handler))
    app.add_handler(CommandHandler("id", my_id, filters=private))
    app.add_handler(CallbackQueryHandler(cancel_booking, pattern=r"^x:"))
    app.add_handler(ConversationHandler(
        entry_points=[CommandHandler("start", start, filters=private),
                      MessageHandler(filters.Text([BOOK_BUTTON]) & private, book)],
        states={
            SERVICE: [CallbackQueryHandler(pick_service, pattern=r"^v:")],
            COLOR: [CallbackQueryHandler(pick_color, pattern=r"^c:")],
            NAME: [MessageHandler(text, get_name)],
            PHONE: [MessageHandler((filters.CONTACT & private) | text, get_phone)],
            DAY: [CallbackQueryHandler(pick_day, pattern=r"^d:")],
            SLOT: [CallbackQueryHandler(pick_slot, pattern=r"^s:"),
                   CallbackQueryHandler(back, pattern=r"^back$")],
        },
        fallbacks=[],
        allow_reentry=True,
    ))
    app.add_handler(CallbackQueryHandler(expired))
    app.run_polling()


if __name__ == "__main__":
    main()