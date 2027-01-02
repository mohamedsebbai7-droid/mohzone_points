"""
MOHZONE POINTS Telegram bot
- Admin ID is configured below.
- Points are internal to this bot; they are NOT official Google Play Points.
- Tasks are created by the admin and users submit completion for admin review.
- Never put your Telegram bot token in this file or share it in chat.
"""
import qrcode
from langdetect import detect, DetectorFactory
from deep_translator import GoogleTranslator
DetectorFactory.seed = 0
import yt_dlp
import instaloader
import asyncio
import tempfile
import shutil

import os
import sqlite3
import ipaddress
from io import BytesIO
from urllib.parse import urlparse
from PIL import Image
import zxingcpp
from datetime import datetime, timezone
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ContextTypes, filters
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = 8971232034
DB_PATH = "mohzone_points.db"

TEXT = {
    "ar": {
        "choose": "أهلاً بك في MOHZONE POINTS 🌟\nاختر اللغة:",
        "home": "مرحباً بك في MOHZONE POINTS 🌟",
        "tasks": "📋 المهام المتاحة",
        "balance": "⭐ رصيدك: {points} نقطة",
        "history": "🧾 سجلّك: {count} عملية ناجحة.",
        "no_tasks": "لا توجد مهام متاحة حالياً.",
        "submit": "إرسال للمراجعة",
        "sent": "تم إرسال المهمة للمراجعة. ستُضاف نقطة واحدة بعد موافقة المدير.",
        "admin": "👑 لوحة المدير",
        "add": "➕ إضافة مهمة",
        "list": "📋 عرض المهام",
        "pending": "🕒 الطلبات المعلّقة",
        "ask_task": "أرسل وصف المهمة الجديدة في رسالة واحدة.",
        "task_added": "تمت إضافة المهمة.",
        "not_admin": "هذه الخاصية للمدير فقط.",
        "pending_none": "لا توجد طلبات معلّقة.",
        "approved": "تم قبول الطلب وإضافة نقطة واحدة.",
        "rejected": "تم رفض الطلب.",
        "language": "تم تغيير اللغة.",
        "back": "رجوع",
    },
    "en": {
        "choose": "Welcome to MOHZONE POINTS 🌟\nChoose your language:",
        "home": "Welcome to MOHZONE POINTS 🌟",
        "tasks": "📋 Available tasks",
        "balance": "⭐ Your balance: {points} point(s)",
        "history": "🧾 Your record: {count} successful task(s).",
        "no_tasks": "There are no available tasks right now.",
        "submit": "Submit for review",
        "sent": "Submitted for review. One point is added after admin approval.",
        "admin": "👑 Admin panel",
        "add": "➕ Add task",
        "list": "📋 List tasks",
        "pending": "🕒 Pending submissions",
        "ask_task": "Send the new task description in one message.",
        "task_added": "Task added.",
        "not_admin": "Admin only.",
        "pending_none": "No pending submissions.",
        "approved": "Approved. One point added.",
        "rejected": "Submission rejected.",
        "language": "Language changed.",
        "back": "Back",
    },
    "fr": {
        "choose": "Bienvenue sur MOHZONE POINTS 🌟\nChoisissez la langue :",
        "home": "Bienvenue sur MOHZONE POINTS 🌟",
        "tasks": "📋 Missions disponibles",
        "balance": "⭐ Votre solde : {points} point(s)",
        "history": "🧾 Historique : {count} mission(s) validée(s).",
        "no_tasks": "Aucune mission disponible pour le moment.",
        "submit": "Envoyer pour vérification",
        "sent": "Envoyé pour vérification. Un point sera ajouté après validation.",
        "admin": "👑 Panneau administrateur",
        "add": "➕ Ajouter une mission",
        "list": "📋 Liste des missions",
        "pending": "🕒 Soumissions en attente",
        "ask_task": "Envoyez la description de la nouvelle mission.",
        "task_added": "Mission ajoutée.",
        "not_admin": "Réservé à l’administrateur.",
        "pending_none": "Aucune soumission en attente.",
        "approved": "Accepté. Un point a été ajouté.",
        "rejected": "Soumission refusée.",
        "language": "Langue modifiée.",
        "back": "Retour",
    },
}

def db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY, lang TEXT DEFAULT 'ar', points INTEGER DEFAULT 0
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS user_consents (
        user_id INTEGER PRIMARY KEY,
        accepted_at TEXT NOT NULL
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT, description TEXT NOT NULL, active INTEGER DEFAULT 1
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS submissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
        task_id INTEGER NOT NULL, status TEXT DEFAULT 'pending',
        UNIQUE(user_id, task_id)
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS promo_codes (
        code TEXT PRIMARY KEY, points REAL NOT NULL, active INTEGER DEFAULT 1
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS promo_uses (
        user_id INTEGER NOT NULL, code TEXT NOT NULL,
        used_at TEXT NOT NULL, UNIQUE(user_id, code)
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS daily_claims (
        user_id INTEGER PRIMARY KEY, claimed_at TEXT NOT NULL
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS referrals (
        invited_id INTEGER PRIMARY KEY, referrer_id INTEGER NOT NULL,
        rewarded INTEGER DEFAULT 0
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS user_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        full_name TEXT NOT NULL,
        username TEXT,
        report TEXT NOT NULL,
        created_at TEXT NOT NULL,
        status TEXT DEFAULT 'pending'
    )""")

    con.execute("""CREATE TABLE IF NOT EXISTS user_suggestions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        full_name TEXT NOT NULL,
        username TEXT,
        suggestion TEXT NOT NULL,
        created_at TEXT NOT NULL,
        status TEXT DEFAULT 'pending'
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS recovery_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        issue TEXT NOT NULL,
        status TEXT DEFAULT 'pending',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        admin_note TEXT DEFAULT ''
    )""")

    columns = {row[1] for row in con.execute("PRAGMA table_info(promo_codes)")}
    for name, definition in [
        ("expires_at", "TEXT"),
        ("max_uses", "INTEGER"),
    ]:
        if name not in columns:
            con.execute(f"ALTER TABLE promo_codes ADD COLUMN {name} {definition}")

    con.execute("""CREATE TABLE IF NOT EXISTS market_ads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        seller_id INTEGER NOT NULL,
        seller_username TEXT,
        category TEXT NOT NULL,
        ad_type TEXT NOT NULL,
        description TEXT NOT NULL,
        photo_file_id TEXT NOT NULL,
        status TEXT DEFAULT 'pending',
        created_at TEXT NOT NULL
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS market_contacts (
        buyer_id INTEGER NOT NULL,
        ad_id INTEGER NOT NULL,
        contacted_at TEXT NOT NULL,
        UNIQUE(buyer_id, ad_id)
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS store_sections (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        url TEXT NOT NULL
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS points_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        admin_id INTEGER,
        amount REAL NOT NULL,
        transaction_type TEXT NOT NULL,
        reason TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""")
    con.commit()
    return con

def ensure_user(user_id):
    con = db()
    con.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (user_id,))
    con.commit()
    row = con.execute("SELECT lang, points FROM users WHERE user_id=?", (user_id,)).fetchone()
    con.close()
    return row

def lang_of(user_id):
    return "ar"

def t(user_id, key, **kwargs):
    return TEXT["ar"].get(key, key).format(**kwargs)

def save_previous_page(context, message):
    content = message.text if message.text is not None else message.caption
    if content is None:
        return

    kind = "text" if message.text is not None else "caption"
    entities = message.entities if kind == "text" else message.caption_entities

    keyboard = []
    if message.reply_markup:
        for row in message.reply_markup.inline_keyboard:
            saved_row = []
            for button in row:
                saved_row.append({
                    "text": button.text,
                    "callback_data": button.callback_data,
                    "url": button.url
                })
            keyboard.append(saved_row)

    stack = context.user_data.setdefault("nav_stack", [])
    stack.append({
        "kind": kind,
        "content": content,
        "entities": entities,
        "keyboard": keyboard
    })
    if len(stack) > 30:
        del stack[:-30]


def back_keyboard():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🔙 الرجوع للخلف", callback_data="back")
    ]])


async def restore_previous_page(q, context):
    stack = context.user_data.get("nav_stack", [])
    if not stack:
        return False

    page = stack[-1]
    kind = page["kind"]

    if kind == "text" and q.message.text is None:
        return False

    if kind == "caption" and q.message.caption is None:
        return False

    rows = []
    for saved_row in page["keyboard"]:
        row = []
        for item in saved_row:
            kwargs = {}
            if item["callback_data"] is not None:
                kwargs["callback_data"] = item["callback_data"]
            if item["url"] is not None:
                kwargs["url"] = item["url"]
            if kwargs:
                row.append(InlineKeyboardButton(item["text"], **kwargs))
        if row:
            rows.append(row)

    markup = InlineKeyboardMarkup(rows) if rows else None

    if kind == "text":
        await q.edit_message_text(
            text=page["content"],
            entities=page["entities"],
            reply_markup=markup
        )
    else:
        await q.edit_message_caption(
            caption=page["content"],
            caption_entities=page["entities"],
            reply_markup=markup
        )

    stack.pop()
    return True


def home_keyboard(user_id):
    buttons = [
        ("🚀 نقاط التشغيل", "points_operation"),
        ("🌐 الترجمة", "translate"),
        ("🔐 مولّد كلمات المرور", "password_generator"),
        ("💰 نقاطي", "balance"),
        ("🆔 المعرّف الخاص بي", "identity"),
        ("🛡️ دليل الأمان الرقمي", "security_guide"),
        ("🎁 ربح النقاط", "earn_points"),
        ("📞 اتصال أي رقم", "call_phone"),
        ("📸 معلومات إنستغرام", "instagram_info"),
        ("🎵 معلومات تيك توك", "tiktok_info"),
        ("🎬 مشاهدة الأفلام", "watch_movies"),
        ("📱 كاشف الأرقام", "number_detector"),
        ("📷 قارئ QR", "qr_scan"),
        ("🔳 إنشاء باركود QR", "create_qr"),
        ("✨ زخرفة النصوص", "text_decorate"),
        ("🔁 تكرار النصوص", "repeat_texts"),
        ("🔎 البحث عن الحساب بالآيدي", "search_telegram_id"),
        ("🔗 رابط الدردشة السريع", "quick_chat_link"),
        ("📜 شروط استخدام البوت", "terms"),
        ("🎬 تحميل فيديوهات السوشيال ميديا", "video_download"),
        ("♥ شكر خاص", "special_thanks"),
        ("👨‍💻 التواصل مع المطورين", "contact_developers"),
        ("🛠️ الإبلاغ عن مشكلة", "report_problem"),
        ("💡 اقتراحات على البوت", "suggest_bot"),
        ("🛒 المتجر", "store"),
    ]

    rows = [
        [InlineKeyboardButton(text, callback_data=callback)]
        for text, callback in buttons
    ]

    if user_id == ADMIN_ID:
        rows.append([
            InlineKeyboardButton("⚙️ لوحة الإدارة", callback_data="admin")
        ])

    return InlineKeyboardMarkup(rows)


REQUIRED_CHATS = [
    ("@mohzoendz", "📢 قناة MOHZONEDZ", "https://t.me/mohzoendz"),
    (-1006009233540, "👥 قروب MOHZONEDZ TECH", "https://t.me/+YLfPgTxMeARiZjZk"),
]

async def check_subscription(user_id, context):
    for chat_id, _, _ in REQUIRED_CHATS:
        try:
            member = await context.bot.get_chat_member(chat_id, user_id)
            if member.status not in ("member", "administrator", "creator"):
                return False
        except Exception:
            return False
    return True

def subscription_keyboard():
    rows = [
        [InlineKeyboardButton("📸 إنستغرام 1", url="https://www.instagram.com/_luxx_moh_amed?dmpr=cGFjOW54NXVpc2x6")],
        [InlineKeyboardButton("📸 إنستغرام 2", url="https://www.instagram.com/mohamed_pra_ime?lqvp=aHdnZ2EzejluMWU5")],
        [InlineKeyboardButton("💬 مجموعة إنستغرام", url="https://ig.me/j/FVd83GIoe2ickDjH/")],
    ]
    rows.extend([
        [InlineKeyboardButton(label, url=link)]
        for _, label, link in REQUIRED_CHATS
    ])
    rows.append([InlineKeyboardButton("✅ تحقّق من الاشتراك", callback_data="check_subscription")])
    return InlineKeyboardMarkup(rows)


def reward_referral(user_id):
    con = db()
    con.execute("BEGIN IMMEDIATE")
    row = con.execute(
        "SELECT referrer_id, rewarded FROM referrals WHERE invited_id=?",
        (user_id,)
    ).fetchone()

    if row and not row[1] and row[0] != user_id:
        con.execute("UPDATE users SET points=points+2 WHERE user_id=?", (row[0],))
        con.execute("UPDATE referrals SET rewarded=1 WHERE invited_id=?", (user_id,))
        con.commit()
        con.close()
        return True

    con.commit()
    con.close()
    return False



def has_accepted_terms(user_id):
    con = db()
    row = con.execute(
        "SELECT 1 FROM user_consents WHERE user_id=?", (user_id,)
    ).fetchone()
    con.close()
    return row is not None


def consent_terms_text():
    return (
        "📜 شروط استخدام MOHZONE POINTS\n\n"
        "1️⃣ يُمنع استخدام البوت في أي نشاط غير قانوني.\n"
        "2️⃣ يُمنع الاحتيال والابتزاز وسرقة الحسابات.\n"
        "3️⃣ احترم خصوصية الآخرين ولا تنشر معلوماتهم دون موافقتهم.\n"
        "4️⃣ فحص الأجهزة يتطلب موافقة صاحب الجهاز.\n"
        "5️⃣ البطاقات التجريبية غير صالحة للدفع الحقيقي.\n"
        "6️⃣ يجب أن تكون إعلانات الحسابات صادقة وغير مسروقة.\n"
        "7️⃣ النقاط رصيد داخلي وليست أموالاً حقيقية.\n\n"
        "باستخدامك للبوت فإنك توافق على هذه الشروط. ❤️\n\n"
        "اضغط على الموافقة والمتابعة للدخول إلى البوت."
    )


def consent_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ الموافقة والمتابعة", callback_data="accept_terms")]
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    ensure_user(uid)

    if uid == ADMIN_ID and context.args and context.args[0] == "preview_subscription":
        await update.message.reply_text(
            "💎 MOHZONE POINTS\n"
            "🔐 شاشة الاشتراك الإجباري\n\n"
            "مرحباً بك! افتح الروابط المطلوبة، ثم اضغط تحقق من الاشتراك.",
            reply_markup=subscription_keyboard()
        )
        return

    if context.args and context.args[0].startswith("ref_"):
        try:
            referrer = int(context.args[0][4:])
            if referrer != uid:
                con = db()
                exists = con.execute(
                    "SELECT 1 FROM users WHERE user_id=?", (referrer,)
                ).fetchone()
                if exists:
                    con.execute(
                        "INSERT OR IGNORE INTO referrals(invited_id, referrer_id) VALUES(?, ?)",
                        (uid, referrer)
                    )
                    con.commit()
                con.close()
        except ValueError:
            pass

    if uid != ADMIN_ID and not await check_subscription(uid, context):
        await update.message.reply_text(
            "🔒 للاستخدام، اشترك أولاً في القناة والقروب ثم اضغط تحقق من الاشتراك.",
            reply_markup=subscription_keyboard()
        )
        return

    if uid != ADMIN_ID and not has_accepted_terms(uid):
        await update.message.reply_text(
            consent_terms_text(),
            reply_markup=consent_keyboard()
        )
        return

    con = db()
    con.close()
    con = db()
    points = con.execute(
        "SELECT points FROM users WHERE user_id=?", (uid,)
    ).fetchone()[0]
    completed = con.execute(
        "SELECT COUNT(*) FROM submissions WHERE user_id=? AND status='approved'",
        (uid,)
    ).fetchone()[0]
    con.close()

    name = update.effective_user.first_name or "صديقي"
    await update.message.reply_text(
        f"🕹️ MOHZONE POINTS • منصة النقاط\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"👋 مرحباً بك يا {name}!\n\n"
        f"منصتك للعروض والمهام والتوعية الأمنية وجمع النقاط.\n\n"
        f"💰 رصيدك المتاح: {points:g} نقطة\n"
        f"📦 المهام المكتملة: {completed}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"👇 اختر الإجراء المطلوب من القائمة:",
        reply_markup=home_keyboard(uid)
    )


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    ensure_user(uid)

    if uid != ADMIN_ID and not await check_subscription(uid, context):
        await update.message.reply_text(
            "🔒 يجب الاشتراك في القناة والقروب أولاً.",
            reply_markup=subscription_keyboard()
        )
        return

    if uid != ADMIN_ID and not has_accepted_terms(uid):
        await update.message.reply_text(
            consent_terms_text(),
            reply_markup=consent_keyboard()
        )
        return

    await update.message.reply_text(
        "🕹️ MOHZONE POINTS\n👇 اختر الخدمة التي تريدها:",
        reply_markup=home_keyboard(uid)
    )

async def callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    try:
        await q.answer()
    except Exception:
        pass
    uid = q.from_user.id
    ensure_user(uid)
    data = q.data

    if data != "translate" and not data.startswith("translate_to_"):
        context.user_data.pop("awaiting_translation_text", None)

    if uid != ADMIN_ID and data not in ("check_subscription", "accept_terms"):
        if not await check_subscription(uid, context):
            await q.message.reply_text(
                "🔒 يجب الاشتراك في القناة والقروب أولاً.",
                reply_markup=subscription_keyboard()
            )
            return

    if uid != ADMIN_ID and data not in ("check_subscription", "accept_terms"):
        if not has_accepted_terms(uid):
            await q.message.reply_text(
                consent_terms_text(),
                reply_markup=consent_keyboard()
            )
            return

    if data == "translate":
        context.user_data.pop("translation_text", None)
        context.user_data.pop("translation_source", None)
        context.user_data["awaiting_translation_text"] = True
        await q.edit_message_text(
            "🌐 أرسل النص الذي تريد ترجمته. سأحدد لغته تلقائياً."
        )
        return

    elif data.startswith("translate_to_"):
        target = data.replace("translate_to_", "", 1)
        source = context.user_data.get("translation_source")
        original = context.user_data.get("translation_text")

        if target not in ("ar", "en", "fr") or not original or not source:
            await q.edit_message_text(
                "❌ انتهت عملية الترجمة. أرسل النص من جديد.",
                reply_markup=home_keyboard(uid)
            )
            return

        try:
            translated = await asyncio.to_thread(
                GoogleTranslator(source=source, target=target).translate,
                original
            )
            context.user_data.pop("translation_text", None)
            context.user_data.pop("translation_source", None)
            result = f"🌐 الترجمة:\n\n{translated}"
            for start in range(0, len(result), 3900):
                await q.message.reply_text(
                    result[start:start + 3900],
                    reply_markup=home_keyboard(uid) if start + 3900 >= len(result) else None
                )
            try:
                await q.delete_message()
            except Exception:
                pass
        except Exception:
            await q.edit_message_text(
                "❌ تعذرت الترجمة حالياً. حاول مرة أخرى.",
                reply_markup=home_keyboard(uid)
            )
        return

    elif data == "admin_user_count":
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
            return
        count_con = db()
        try:
            count = count_con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        finally:
            count_con.close()
        await q.edit_message_text(
            f"👥 عدد المستخدمين المسجلين: {count}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="admin")
            ]])
        )
        return

    elif data == "points_operation":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ نعم، متابعة", callback_data="points_operation_confirm")],
            [InlineKeyboardButton("❌ لا، إلغاء", callback_data="points_operation_cancel")]
        ])
        await q.edit_message_text(
            "🚀 نقاط التشغيل\n\n"
            "هل أنت متأكد من المتابعة؟\n"
            "سيتم خصم 10 نقاط من رصيدك عند الموافقة.",
            reply_markup=kb
        )
        return

    elif data == "points_operation_cancel":
        await q.edit_message_text("❌ تم إلغاء العملية. لم يتم خصم أي نقاط.")
        return

    elif data == "points_operation_confirm":
        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()
            balance = row[0] if row else 0

            if balance < 10:
                con.rollback()
                await q.edit_message_text(
                    "عذراً عزيزي، هذا العرض يتطلب 10 نقاط.\n"
                    f"💎 رصيدك الحالي: {balance:g} نقطة."
                )
                return

            con.execute(
                "UPDATE users SET points=points-10 WHERE user_id=? AND points>=10",
                (uid,)
            )
            if con.execute("SELECT changes()").fetchone()[0] != 1:
                con.rollback()
                await q.edit_message_text("عذراً، رصيدك غير كافٍ لإتمام العملية.")
                return

            con.execute(
                """INSERT INTO points_history
                (user_id, admin_id, amount, transaction_type, reason, created_at)
                VALUES (?, NULL, -10, 'service', ?, ?)""",
                (uid, "صندوق نقاط التشغيل", datetime.now(timezone.utc).isoformat())
            )
            con.commit()

            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("🤖 بوت التليجرام", url="https://t.me/PlayQuestsGoogleBot")],
                [InlineKeyboardButton("📲 فتح التطبيق الآن", url="https://app.astahub.site/open")],
                [InlineKeyboardButton("⬇️ تثبيت التطبيق", url="https://app.astahub.site/download")]
            ])
            await q.edit_message_text(
                "🚀 تطبيق Quest Google التجريبي للأندرويد\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                "يمكنك زيارة صفحة التطبيق أو تنزيل ملف APK من الروابط أدناه.\n\n"
                "⚠️ تنبيه: التطبيق ورابط التحميل من مصدر خارجي. "
                "لم يتم التحقق من سلامة الملف أو اعتماده من Google. "
                "لا تتجاوز تحذيرات أمان أندرويد.\n\n"
                f"✅ تم خصم 10 نقاط. رصيدك المتبقي: {balance - 10:g} نقطة.",
                reply_markup=kb
            )
        except Exception:
            con.rollback()
            await q.message.reply_text("⚠️ حدث خطأ، لم تكتمل العملية. حاول مجدداً.")
        finally:
            con.close()
        return

    if data == "password_generator":
        import secrets
        import string

        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()

            if not row or row[0] < 1:
                balance = row[0] if row else 0
                con.rollback()
                await q.message.reply_text(
                    f"❌ رصيدك غير كافٍ.\n"
                    f"💎 رصيدك الحالي: {balance:g} نقطة.\n"
                    "🎁 يمكنك ربح النقاط من القائمة الرئيسية."
                )
                return

            alphabet = string.ascii_letters + string.digits + "!@#$%^&*_-+="
            passwords = [
                "".join(secrets.choice(alphabet) for _ in range(20))
                for _ in range(30)
            ]

            message = (
                "🔐 مولّد كلمات المرور القوية\n\n"
                "إليك 30 كلمة مرور عشوائية جديدة. "
                "كل كلمة تتكون من 20 خانة وتضم حروفاً وأرقاماً ورموزاً.\n\n"
                + "\n".join(
                    f"{i}. {password}"
                    for i, password in enumerate(passwords, 1)
                )
                + "\n\n⚠️ احفظ كلمات المرور في مكان آمن ولا تشاركها."
            )

            await q.message.reply_text(message)

            con.execute(
                "UPDATE users SET points=points-1 WHERE user_id=?",
                (uid,)
            )
            con.execute(
                """INSERT INTO points_history
                (user_id, admin_id, amount, transaction_type, reason, created_at)
                VALUES (?, NULL, -1, 'service', ?, ?)""",
                (uid, "توليد 30 كلمة مرور", datetime.now(timezone.utc).isoformat())
            )
            con.commit()

            balance = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()[0]

            await q.message.reply_text(
                "✅ تم خصم نقطة واحدة مقابل إنشاء كلمات المرور.\n"
                f"💎 رصيدك الآن: {balance:g} نقطة."
            )
        except Exception:
            con.rollback()
            await q.message.reply_text(
                "⚠️ حدث خطأ أثناء تنفيذ الخدمة. يرجى المحاولة لاحقاً."
            )
        finally:
            con.close()
        return

    if data == "back":
        restored = await restore_previous_page(q, context)
        if not restored:
            if uid == ADMIN_ID:
                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton(t(uid, "add"), callback_data="admin_add")],
                    [InlineKeyboardButton(t(uid, "list"), callback_data="admin_list")],
                    [InlineKeyboardButton(t(uid, "pending"), callback_data="admin_pending")],
                    [InlineKeyboardButton("🎟️ إنشاء كود برومو", callback_data="admin_promo_menu")],
                    [InlineKeyboardButton("💎 إدارة نقاط المستخدمين", callback_data="admin_points")],
                    [InlineKeyboardButton("📩 بلاغات المستخدمين", callback_data="admin_reports")],
                    [InlineKeyboardButton("💡 اقتراحات المستخدمين", callback_data="admin_suggestions")],
                    [InlineKeyboardButton("📦 إعلانات السوق المعلقة", callback_data="market_pending")],
                    [InlineKeyboardButton("🛍️ إدارة أقسام المتجر", callback_data="admin_store_sections")],
                    [InlineKeyboardButton("👁️ معاينة الاشتراك الإجباري", callback_data="preview_subscription")],
                    [InlineKeyboardButton("👥 عدد المستخدمين", callback_data="admin_user_count")],
                ])
                await q.edit_message_text(t(uid, "admin"), reply_markup=kb)
            else:
                await q.edit_message_text("🕹️ القائمة الرئيسية", reply_markup=home_keyboard(uid))
        return

    con = db()

    if data == "contact_developers":
        save_previous_page(context, q.message)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("👨‍💻 المطور الأول", url="tg://user?id=8936708160")],
            [InlineKeyboardButton("👑 المطور الثاني", url="tg://user?id=8971232034")],
            [InlineKeyboardButton("🔙 الرجوع للخلف", callback_data="back")]
        ])
        await q.edit_message_text(
            "👨‍💻 التواصل مع المطورين\n\n"
            "يمكنك الضغط على اسم المطور لفتح محادثته على تيليجرام.\n"
            "نحن هنا لمساعدتك ❤️",
            reply_markup=kb
        )
        return

    if data == "quick_chat_link":
        save_previous_page(context, q.message)
        context.user_data["awaiting_chat_full_phone"] = True
        await q.edit_message_text(
            "🔗 رابط الدردشة السريع\n\n"
            "📞 أرسل رقم الهاتف كاملاً بالصيغة الدولية مع رمز +.\n"
            "مثال: +213555123456",
            reply_markup=back_keyboard()
        )
        return

    if data == "search_telegram_id":
        save_previous_page(context, q.message)
        context.user_data["awaiting_telegram_search_id"] = True
        await q.edit_message_text(
            "🔎 البحث عن حساب تيليجرام\n\n"
            "🆔 أرسل معرّف الحساب الرقمي للبحث عن معلوماته المتاحة.\n"
            "ℹ️ البحث متاح عن الحسابات المسجلة في البوت.",
            reply_markup=back_keyboard()
        )
        return
    if data == "suggest_bot":
        save_previous_page(context, q.message)
        context.user_data["awaiting_bot_suggestion"] = True
        await q.edit_message_text(
            "💡 اقتراحات على البوت\n\n"
            "📝 أرسل اقتراحك لتطوير البوت أو إضافة ميزة جديدة.\n"
            "📩 سيصل اقتراحك إلى الإدارة.",
            reply_markup=back_keyboard()
        )
        return

    if data == "report_problem":
        save_previous_page(context, q.message)
        context.user_data["awaiting_report_problem"] = True
        await q.edit_message_text(
            "🛠️ الإبلاغ عن مشكلة\n\n"
            "📝 يرجى كتابة المشكلة التي واجهتك بالتفصيل.\n"
            "📩 سيصل بلاغك إلى إدارة البوت.",
            reply_markup=back_keyboard()
        )
        return

    if data == "special_thanks":
        msg = (
            "📢 رسالة شكر وتنبيه مهم!\n\n"
            "أولاً: الشكر لله عز وجل على توفيقه.\n\n"
            "ثانياً: شكراً لكل من يشارك البوت ورابط الدعوة، "
            "دعمكم يسعدنا ويستمر بنا! ❤️\n\n"
            "⚠️ تنبيه: استخدام البوت في أي أفعال غير قانونية "
            "أو للإضرار بالآخرين جريمة نكراء وستحاسب عليها أمام الله.\n\n"
            "🤖 رابط البوت: @MohZonePointsBot\n\n"
            "👑 مع تحيات: لكل من يدعم البوت"
        )
        save_previous_page(context, q.message)
        await q.edit_message_text(
            msg,
            reply_markup=back_keyboard()
        )
    elif data == "terms":
        msg = (
            "📜 شروط استخدام MOHZONE POINTS\n\n"
            "1️⃣ يُمنع استخدام البوت في أي نشاط غير قانوني.\n"
            "2️⃣ يُمنع الاحتيال والابتزاز وسرقة الحسابات.\n"
            "3️⃣ احترم خصوصية الآخرين ولا تنشر معلوماتهم دون موافقتهم.\n"
            "4️⃣ فحص الأجهزة يتطلب موافقة صاحب الجهاز.\n"
            "5️⃣ البطاقات التجريبية غير صالحة للدفع الحقيقي.\n"
            "6️⃣ يجب أن تكون إعلانات الحسابات صادقة وغير مسروقة.\n"
            "7️⃣ النقاط رصيد داخلي وليست أموالاً حقيقية.\n\n"
            "باستخدامك للبوت فإنك توافق على هذه الشروط. ❤️"
        )
        save_previous_page(context, q.message)
        await q.edit_message_text(msg, reply_markup=back_keyboard())
    elif data == "preview_subscription":
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
        else:
            await q.message.reply_text(
                "💎 MOHZONE POINTS\n"
                "🔐 شاشة الاشتراك الإجباري\n\n"
                "مرحباً بك! افتح الروابط المطلوبة، ثم اضغط تحقق من الاشتراك.",
                reply_markup=subscription_keyboard()
            )
    elif data == "check_subscription":
        if uid == ADMIN_ID or await check_subscription(uid, context):
            reward_referral(uid)
            con.commit()

            if uid != ADMIN_ID and not has_accepted_terms(uid):
                await q.edit_message_text(
                    consent_terms_text(),
                    reply_markup=consent_keyboard()
                )
            else:
                await q.edit_message_text(
                    "✅ تم التحقق من اشتراكك بنجاح! أهلاً بك في MOHZONE POINTS 🌟\n\n🛡️ القائمة الرئيسية",
                    reply_markup=home_keyboard(uid)
                )
        else:
            await q.answer("❌ لم تشترك في القناة والقروب بعد.", show_alert=True)
    elif data == "accept_terms":
        if uid != ADMIN_ID and not await check_subscription(uid, context):
            await q.answer("❌ يجب إكمال الاشتراك أولاً.", show_alert=True)
            return

        con.execute(
            "INSERT OR IGNORE INTO user_consents (user_id, accepted_at) VALUES (?, ?)",
            (uid, datetime.now(timezone.utc).isoformat())
        )
        con.commit()

        try:
            await q.message.delete()
        except Exception:
            await q.edit_message_text(
                "✅ تمت الموافقة على الشروط. أهلاً بك في MOHZONE POINTS 🌟",
                reply_markup=home_keyboard(uid)
            )
            return

        await context.bot.send_message(
            chat_id=uid,
            text="🕹️ MOHZONE POINTS\n👇 اختر الخدمة التي تريدها:",
            reply_markup=home_keyboard(uid)
        )

    elif data == "balance":
        points = con.execute(
            "SELECT points FROM users WHERE user_id=?", (uid,)
        ).fetchone()[0]
        count = con.execute(
            "SELECT COUNT(*) FROM submissions WHERE user_id=? AND status='approved'",
            (uid,)
        ).fetchone()[0]
        paid_count, spent = con.execute(
            """SELECT COUNT(*), COALESCE(SUM(-amount), 0)
            FROM points_history
            WHERE user_id=? AND transaction_type='service'""",
            (uid,)
        ).fetchone()
        await q.message.reply_text(
            f"💰 رصيد نقاطك: {points:g} نقطة\n"
            f"📦 المهام المكتملة: {count}\n"
            f"🛠️ الخدمات المدفوعة المستخدمة: {paid_count}\n"
            f"💸 مجموع النقاط المصروفة على الخدمات: {spent:g} نقطة\n\n"
            "🎁 يمكنك جمع المزيد من النقاط عبر العروض والمهام."
        )
    elif data == "call_phone":
        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()

            if not row or row[0] < 2:
                current_points = row[0] if row else 0
                con.rollback()
                name = q.from_user.first_name or "صديقي"
                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🎁 ربح النقاط", callback_data="earn_points")],
                    [InlineKeyboardButton("🔙 الرئيسية", callback_data="home")]
                ])
                await q.edit_message_text(
                    f"عذراً عزيزي {name} ❤️\n"
                    f"رصيدك الحالي: {current_points:g} نقطة.\n"
                    "تحتاج هذه الخدمة إلى نقطتين.\n"
                    "يمكنك جمع النقاط من زر ربح النقاط.",
                    reply_markup=kb
                )
            else:
                con.execute(
                    "UPDATE users SET points=points-2 WHERE user_id=?",
                    (uid,)
                )
                con.execute(
                    """INSERT INTO points_history
                    (user_id, admin_id, amount, transaction_type, reason, created_at)
                    VALUES (?, NULL, -2, 'service', ?, ?)""",
                    (uid, "الاتصال بأي رقم", datetime.now(timezone.utc).isoformat())
                )
                con.commit()

                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🌐 فتح خدمة الاتصال", url="https://callmyphone.org/app")],
                    [InlineKeyboardButton("🔙 الرئيسية", callback_data="home")]
                ])
                await q.edit_message_text(
                    "📞 اتصال أي رقم\n\n"
                    "✅ تم خصم نقطتين من رصيدك.\n"
                    "تتيح هذه الخدمة طلب رنين على رقم هاتف.\n"
                    "استخدمها على رقمك أو بموافقة صاحبه فقط.",
                    reply_markup=kb
                )
        except Exception:
            con.rollback()
            await q.answer("❌ تعذّر إتمام العملية.", show_alert=True)
        finally:
            con.close()

    elif data in ("watch_movies", "number_detector"):
        services = {
            "watch_movies": ("مشاهدة الأفلام", "https://t.me/Shahedv_bot"),
            "number_detector": ("كاشف الأرقام", "https://t.me/tellwhoobot"),
        }
        service_name, service_url = services[data]
        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()

            if not row or row[0] < 1:
                current_points = row[0] if row else 0
                con.rollback()
                name = q.from_user.first_name or "صديقي"
                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🎁 ربح النقاط", callback_data="earn_points")],
                    [InlineKeyboardButton("🔙 الرئيسية", callback_data="home")]
                ])
                await q.edit_message_text(
                    f"عذراً عزيزي {name} ❤️\n"
                    f"رصيدك الحالي: {current_points:g} نقطة.\n"
                    "تحتاج هذه الخدمة إلى نقطة واحدة.\n"
                    "يمكنك جمع النقاط من زر ربح النقاط.",
                    reply_markup=kb
                )
            else:
                con.execute(
                    "UPDATE users SET points=points-1 WHERE user_id=?",
                    (uid,)
                )
                con.execute(
                    """INSERT INTO points_history
                    (user_id, admin_id, amount, transaction_type, reason, created_at)
                    VALUES (?, NULL, -1, 'service', ?, ?)""",
                    (uid, service_name, datetime.now(timezone.utc).isoformat())
                )
                con.commit()

                balance = con.execute(
                    "SELECT points FROM users WHERE user_id=?", (uid,)
                ).fetchone()[0]

                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🌐 فتح الخدمة", url=service_url)],
                    [InlineKeyboardButton("🔙 الرئيسية", callback_data="home")]
                ])
                await q.edit_message_text(
                    f"✅ تم خصم نقطة واحدة مقابل {service_name}.\n"
                    f"💰 رصيدك الحالي: {balance:g} نقطة.\n\n"
                    "اضغط على الزر أدناه لفتح الخدمة الخارجية.",
                    reply_markup=kb
                )
        except Exception:
            con.rollback()
            await q.answer("❌ تعذّر إتمام العملية.", show_alert=True)
        finally:
            con.close()

    elif data == "repeat_texts":
        context.user_data["awaiting_repeat_text"] = True
        context.user_data.pop("awaiting_repeat_count", None)
        context.user_data.pop("repeat_text_value", None)
        save_previous_page(context, q.message)
        await q.edit_message_text(
            "🔁 تكرار النصوص\n\nأرسل النص الذي تريد تكراره.",
            reply_markup=back_keyboard()
        )

    elif data == "text_decorate":
        context.user_data["awaiting_decoration"] = True
        context.user_data["awaiting_instagram"] = False
        context.user_data["awaiting_tiktok"] = False
        save_previous_page(context, q.message)
        await q.edit_message_text(
            "✨ زخرفة النصوص\n\nأرسل النص الذي تريد زخرفته.",
            reply_markup=back_keyboard()
        )

    elif data == "instagram_info":
        context.user_data["awaiting_instagram"] = True
        context.user_data["awaiting_decoration"] = False
        context.user_data["awaiting_tiktok"] = False
        save_previous_page(context, q.message)
        await q.edit_message_text(
            "📸 معلومات إنستغرام\n\nأرسل اسم المستخدم أو رابط الحساب العام.",
            reply_markup=back_keyboard()
        )

    elif data == "tiktok_info":
        context.user_data["awaiting_tiktok"] = True
        context.user_data["awaiting_decoration"] = False
        context.user_data["awaiting_instagram"] = False
        save_previous_page(context, q.message)
        await q.edit_message_text(
            "🎵 معلومات تيك توك\n\nأرسل اسم المستخدم أو رابط الحساب العام.",
            reply_markup=back_keyboard()
        )

    elif data == "store":
        sections = con.execute(
            "SELECT id, name, url FROM store_sections ORDER BY id"
        ).fetchall()
        rows = [
            [InlineKeyboardButton("🎮 الحسابات", callback_data="accounts")]
        ]
        for section_id, name, url in sections:
            rows.append([InlineKeyboardButton(name, url=url)])
        rows.append([
            InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="home")
        ])
        await q.edit_message_text(
            "🛒 المتجر\n\nاختر القسم الذي تريده:",
            reply_markup=InlineKeyboardMarkup(rows)
        )

    elif data == "accounts":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🟢 حسابات Google Play Points الأمريكية", callback_data="account_google")],
            [InlineKeyboardButton("⚽ حسابات بيس", callback_data="account_pes")],
            [InlineKeyboardButton("🔥 حسابات فري فاير", callback_data="account_ff")],
            [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="home")]
        ])
        await q.edit_message_text("🎮 سوق الحسابات\n\nاختر نوع الحساب:", reply_markup=kb)

    elif data in ("account_google", "account_pes", "account_ff"):
        names = {
            "account_google": "Google Play Points الأمريكية",
            "account_pes": "بيس",
            "account_ff": "فري فاير"
        }
        context.user_data["account_category"] = data
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🛒 شراء", callback_data="market_buy")],
            [InlineKeyboardButton("💰 بيع", callback_data="market_sell")],
            [InlineKeyboardButton("🔄 تبادل", callback_data="market_exchange_menu")],
            [InlineKeyboardButton("🔙 أنواع الحسابات", callback_data="accounts")]
        ])
        await q.edit_message_text(
            f"🎮 {names[data]}\n\nاختر العملية التي تريدها:",
            reply_markup=kb
        )

    elif data == "market_buy":
        category = context.user_data.get("account_category")
        if not category:
            await q.answer("اختر نوع الحساب أولاً.", show_alert=True)
            return
        rows = con.execute(
            """SELECT id, seller_username, description, photo_file_id
               FROM market_ads
               WHERE category=? AND ad_type='sell' AND status='active'
               ORDER BY id DESC LIMIT 20""",
            (category,)
        ).fetchall()
        if not rows:
            await q.edit_message_text(
                "📦 لا توجد حسابات متوفرة حالياً.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="home")
                ]])
            )
            return
        await q.edit_message_text("🛒 الحسابات المتوفرة:")
        for ad_id, username, description, photo_id in rows:
            caption = f"📦 إعلان رقم #{ad_id}\n👤 البائع: @{username}\n\n{description}"
            kb = InlineKeyboardMarkup([[
                InlineKeyboardButton("📩 التواصل مع البائع", callback_data=f"market_contact_{ad_id}")
            ]])
            await q.message.reply_photo(
                photo=photo_id, caption=caption, reply_markup=kb
            )

    elif data == "market_exchange_menu":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔍 مشاهدة عروض التبادل", callback_data="market_exchange")],
            [InlineKeyboardButton("📝 نشر عرض تبادل", callback_data="market_post_exchange")],
            [InlineKeyboardButton("🔙 رجوع", callback_data="accounts")]
        ])
        await q.edit_message_text("🔄 قسم التبادل\nاختر ما تريد:", reply_markup=kb)

    elif data == "market_exchange":
        category = context.user_data.get("account_category")
        if not category:
            await q.answer("اختر نوع الحساب أولاً.", show_alert=True)
            return
        rows = con.execute(
            """SELECT id, seller_username, description, photo_file_id
               FROM market_ads
               WHERE category=? AND ad_type='exchange' AND status='active'
               ORDER BY id DESC LIMIT 20""",
            (category,)
        ).fetchall()
        if not rows:
            await q.edit_message_text(
                "🔄 لا توجد عروض تبادل متوفرة حالياً.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="home")
                ]])
            )
            return
        await q.edit_message_text("🔄 عروض التبادل المتوفرة:")
        for ad_id, username, description, photo_id in rows:
            caption = f"📦 إعلان رقم #{ad_id}\n👤 صاحب العرض: @{username}\n\n{description}"
            kb = InlineKeyboardMarkup([[
                InlineKeyboardButton("📩 التواصل مع صاحب العرض", callback_data=f"market_contact_{ad_id}")
            ]])
            await q.message.reply_photo(
                photo=photo_id, caption=caption, reply_markup=kb
            )

    elif data in ("market_sell", "market_post_exchange"):
        user = q.from_user
        context.user_data["market_ad_type"] = (
            "sell" if data == "market_sell" else "exchange"
        )
        context.user_data["awaiting_market_photo"] = True
        await q.edit_message_text(
            "📷 أرسل صورة الحساب الآن.\n"
            "لا ترسل كلمة المرور أو رموز الدخول."
        )

    elif data == "earn_points":
        kb = InlineKeyboardMarkup([
            [
            InlineKeyboardButton("🎁 الهدية اليومية", callback_data="daily_gift")
        ],
        [
            InlineKeyboardButton("👥 دعوة صديق", callback_data="referral")
        ],
        [
            InlineKeyboardButton("🎟️ كود برومو", callback_data="redeem_promo")
        ],
        [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="home")],
        ])
        await q.edit_message_text("💎 ربح النقاط\nاختر طريقة الحصول على النقاط:", reply_markup=kb)
    elif data == "referral":
        link = f"https://t.me/MohZonePointsBot?start=ref_{uid}"
        await q.message.reply_text(
            "👥 رابط دعوتك الخاص:\n"
            f"{link}\n\n"
            "🎁 ستحصل على نقطتين عن كل صديق جديد يشترك في القناة والقروب."
        )
    elif data == "redeem_promo":
        context.user_data["awaiting_user_promo"] = True
        await q.message.reply_text("🎟️ أرسل كود البرومو الآن:")
    elif data == "daily_gift":
        now = datetime.now(timezone.utc)
        now_text = now.isoformat()
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT claimed_at FROM daily_claims WHERE user_id=?", (uid,)).fetchone()
        if row:
            last = datetime.fromisoformat(row[0])
            remaining = 86400 - (now - last).total_seconds()
        else:
            remaining = 0

        if remaining <= 0:
            con.execute("UPDATE users SET points=points+0.5 WHERE user_id=?", (uid,))
            con.execute(
                "INSERT INTO daily_claims(user_id, claimed_at) VALUES(?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET claimed_at=excluded.claimed_at",
                (uid, now_text)
            )
            con.commit()
            await q.message.reply_text("🎁 مبروك! حصلت على 0.5 نقطة. عد بعد 24 ساعة.")
        else:
            hours = int(remaining // 3600)
            minutes = int((remaining % 3600) // 60)
            con.rollback()
            await q.message.reply_text(
                f"⏳ حصلت على هديتك بالفعل. ارجع بعد {hours} ساعة و{minutes} دقيقة."
            )

    elif data == "device_check":
        await q.edit_message_text(
            "🔍 فحص مواصفات الجهاز\n\n"
            "📱 ستتمكن من معرفة بعض المعلومات العامة عن جهازك.\n"
            "🔐 لا تتم مشاركة أي معلومات إلا بعد موافقتك الصريحة.\n\n"
            "⏳ صفحة الفحص قيد التجهيز، وستتوفر بعد نشر الموقع.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="home")
            ]])
        )
    elif data == "video_download":
        context.user_data["awaiting_video_link"] = True
        await q.message.reply_text(
            "🎬 أرسل رابط الفيديو الذي تملك حق تنزيله.\n\n"
            "⚠️ لا ترسل روابط محتوى محمي لا تملك إذناً بتنزيله.\n"
            "⏳ خدمة التحميل قيد التجهيز."
        )
    elif data == "create_qr":
        context.user_data["awaiting_create_qr"] = True
        await q.message.reply_text(
            "🔳 أرسل النص أو الرابط الذي تريد تحويله إلى رمز QR."
        )
    elif data == "qr_scan":
        context.user_data["awaiting_qr_scan"] = True
        await q.message.reply_text(
    "📷 قارئ رمز QR\n\n"
    "أرسل صورة رمز QR التي تريد قراءتها.\n\n"
    "🔍 سيقوم البوت بفحص الصورة واستخراج محتواها، سواء كان رابطاً أو نصاً.\n\n"
    "🔗 إذا كان الرمز يحتوي على رابط، سيظهر لك الرابط مباشرة.\n\n"
    "⚠️ تأكد من أن الصورة واضحة والرمز ظاهر بالكامل."
)
    elif data == "recover_account":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🌐 فتح استرداد Google الرسمي", url="https://accounts.google.com/signin/recovery")],
            [InlineKeyboardButton("📝 إرسال وصف المشكلة", callback_data="recovery_start")],
            [InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="home")]
        ])
        await q.edit_message_text(
            "🚨 مركز استرجاع الحسابات\n\n"
            "1. افتح صفحة Google الرسمية وحاول استرداد حسابك.\n"
            "2. ارجع إلى البوت واضغط إرسال وصف المشكلة.\n"
            "3. اشرح ما حدث دون إرسال كلمة المرور أو رموز التحقق.\n\n"
            "⏳ المتابعة قد تستغرق حتى 15 يوماً، ولا نضمن استرجاع الحساب.",
            reply_markup=kb
        )
    elif data == "recovery_start":
        context.user_data["awaiting_recovery_issue"] = True
        await q.message.reply_text(
            "📝 اكتب وصف المشكلة التي تواجهها مع حساب Google.\n"
            "⚠️ لا ترسل كلمة المرور أو رمز التحقق أو روابط تسجيل الدخول."
        )
    elif data == "identity":
        user = q.from_user
        name = " ".join(filter(None, [user.first_name, user.last_name]))
        username = f"@{user.username}" if user.username else "غير متوفر"
        info = (
            "🕵️ معلومات ملفك الشخصي\n\n"
            f"👤 الاسم: {name}\n"
            f"🔹 اسم المستخدم: {username}\n"
            f"🆔 معرّف تيليجرام: {user.id}\n"
            "🔒 لا يمكن عرض رقم هاتفك بهذه الخدمة."
        )
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="home")]
        ])
        photos = await context.bot.get_user_profile_photos(user.id, limit=1)
        if photos.total_count:
            await q.message.reply_photo(
                photo=photos.photos[0][-1].file_id,
                caption=info,
                reply_markup=kb
            )
        else:
            await q.edit_message_text(info, reply_markup=kb)
    elif data == "account_protection":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(
                "🔐 فحص أمان حساب Google",
                url="https://myaccount.google.com/security-checkup"
            )],
            [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="home")]
        ])
        await q.message.reply_text(
            "🛡️ حماية حسابك مهمة جداً\n\n"
            "🔒 نصائح لحماية حساب Google:\n\n"
            "1️⃣ فعّل ميزة التحقق بخطوتين.\n"
            "2️⃣ لا تشارك كلمة المرور مع أي شخص مجهول.\n"
            "3️⃣ لا تعطِ رموز التحقق لأي شخص.\n"
            "4️⃣ تجنب الروابط والرسائل المشبوهة.\n"
            "5️⃣ راجع الأجهزة المتصلة بحسابك باستمرار.\n\n"
            "❤️ حافظ على حسابك ومعلوماتك الشخصية.",
            reply_markup=kb
        )
    elif data == "security_guide":
        body = """🛡️ دليل الأمان الرقمي الشامل

1️⃣ الروابط المشبوهة
• لا تضغط على روابط مجهولة.
• تحقق من اسم الموقع قبل إدخال بياناتك.
• احذر الروابط المختصرة والرسائل الغريبة.
💡 لا تفتح الرابط إذا لم تكن تثق بمصدره.

2️⃣ التطبيقات المشبوهة
• حمّل التطبيقات من المتاجر الرسمية.
• راجع الأذونات والتقييمات.
• تجنب التطبيقات التي تطلب صلاحيات غير ضرورية.

3️⃣ فحص أمان الأجهزة
• حدّث نظام الهاتف والتطبيقات.
• استخدم أدوات حماية موثوقة.
• لا تتجاهل تحذيرات الجهاز.

4️⃣ تحميل الملفات
• لا تحمّل ملفات من مصادر مجهولة.
• احذر ملفات ZIP وRAR والتطبيقات المعدلة.
• استخدم المواقع الرسمية للتحميل.

5️⃣ تأمين الحسابات
• استخدم كلمة مرور قوية ومختلفة لكل حساب.
• لا تشارك كلمة المرور أو رموز التحقق.
• استخدم مدير كلمات مرور موثوقاً.

6️⃣ التحقق بخطوتين
• فعّل التحقق بخطوتين للحسابات المهمة.
• استخدم تطبيق مصادقة موثوقاً.
• احتفظ برموز الاسترداد في مكان آمن.

7️⃣ سلوكيات يومية
• لا تشارك معلوماتك الشخصية مع مجهولين.
• حدّث التطبيقات والنظام باستمرار.
• راجع أذونات التطبيقات.
• تجنب الشبكات العامة عند استخدام الحسابات الحساسة.

📋 قائمة الأمان اليومية
✅ تحديث النظام والتطبيقات
✅ مراجعة أذونات التطبيقات
✅ تفعيل التحقق بخطوتين
✅ عدم فتح الروابط المشبوهة
✅ عدم تحميل ملفات مجهولة

🔥 تذكّر:
حافظ على بياناتك، ولا تشارك كلمة المرور أو رمز التحقق مع أي شخص."""
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="home")]
        ])
        await q.edit_message_text(body, reply_markup=kb)
    elif data in ("account_security", "phone_security", "phishing", "prevention", "warnings", "recover_account", "help", "security_news", "quiz"):
        pages = {
            "account_security": ("🔐 حماية الحسابات", "• فعّل التحقق بخطوتين.\n• استخدم كلمة مرور قوية ومختلفة لكل حساب.\n• لا تشارك رمز تسجيل الدخول مع أي شخص.\n• راجع الأجهزة والجلسات المتصلة بحسابك."),
            "phone_security": ("📱 حماية الهاتف", "• حدّث نظام الهاتف والتطبيقات.\n• لا تثبّت تطبيقات من مصادر مجهولة.\n• راجع أذونات التطبيقات.\n• استخدم قفلاً آمناً للشاشة."),
            "phishing": ("🎣 كشف الاحتيال", "• احذر الرسائل التي تستعجلك أو تخيفك.\n• افحص اسم الموقع قبل إدخال بياناتك.\n• لا ترسل كلمات المرور أو رموز التحقق.\n• لا تثق بالجوائز والهدايا المجهولة."),
            "prevention": ("🛡️ الوقاية من الاختراق", "• حدّث أجهزتك باستمرار.\n• استخدم المصادقة الثنائية.\n• تجنب شبكات الواي فاي العامة للحسابات الحساسة.\n• احتفظ بنسخة احتياطية من ملفاتك."),
            "warnings": ("⚠️ التحذيرات الأمنية", "تحذير: لا تفتح روابط مجهولة، ولا تثبّت ملفات مشبوهة، ولا تمنح أحداً رمز التحقق أو صلاحية التحكم بجهازك."),
            "recover_account": ("🚨 استرجاع حساب مخترق", "1. استخدم التطبيق أو الموقع الرسمي فقط.\n2. جرّب خيار نسيت كلمة المرور.\n3. أمّن بريدك الإلكتروني ورقم هاتفك.\n4. سجّل الخروج من الأجهزة الغريبة إن أمكن.\n5. تواصل مع دعم المنصة الرسمي إذا فقدت الوصول.\nلا تعطِ كلمة المرور أو رمز التحقق لأي شخص يدّعي أنه سيسترجع حسابك."),
            "help": ("☎️ المساعدة", "لحماية حسابك، لا ترسل إلينا كلمات المرور أو رموز التحقق. استخدم قنوات الدعم الرسمية للمنصة التي تواجه مشكلة فيها."),
            "security_news": ("📢 الأخبار الأمنية", "تابع التنبيهات الأمنية من المواقع الرسمية وشركات التقنية، وثبّت تحديثات الأمان فور توفرها."),
            "quiz": ("🧠 اختبر معلوماتك", "هل مشاركة رمز تسجيل الدخول مع شخص يدّعي أنه من الدعم آمنة؟\nالجواب الصحيح: لا، لا تشارك رمز التحقق مع أي شخص.")
        }
        title, body = pages[data]
        await q.edit_message_text(title + "\n\n" + body, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="home")]]))
    elif data == "home":
        await q.edit_message_text("🛡️ القائمة الرئيسية", reply_markup=home_keyboard(uid))
    elif data == "tasks":
        tasks = con.execute("SELECT id, description FROM tasks WHERE active=1 ORDER BY id DESC").fetchall()
        if not tasks:
            await q.edit_message_text(t(uid, "no_tasks"), reply_markup=home_keyboard(uid))
        else:
            for task_id, desc in tasks[:20]:
                exists = con.execute("SELECT status FROM submissions WHERE user_id=? AND task_id=?", (uid, task_id)).fetchone()
                if exists:
                    status = {"pending":"🕒 قيد المراجعة", "approved":"✅ مقبولة", "rejected":"❌ مرفوضة"}.get(exists[0], exists[0])
                    await q.message.reply_text(f"#{task_id} — {desc}\n{status}")
                else:
                    kb = InlineKeyboardMarkup([[InlineKeyboardButton(t(uid, "submit"), callback_data=f"submit_{task_id}")]])
                    await q.message.reply_text(f"#{task_id} — {desc}", reply_markup=kb)
            await q.message.reply_text(t(uid, "home"), reply_markup=home_keyboard(uid))
    elif data.startswith("submit_"):
        task_id = int(data.split("_", 1)[1])
        task = con.execute("SELECT id FROM tasks WHERE id=? AND active=1", (task_id,)).fetchone()
        if task:
            try:
                con.execute("INSERT INTO submissions(user_id, task_id) VALUES(?,?)", (uid, task_id))
                con.commit()
                await q.edit_message_reply_markup(reply_markup=None)
                await q.message.reply_text(t(uid, "sent"))
                if ADMIN_ID:
                    await context.bot.send_message(ADMIN_ID, f"طلب مراجعة جديد\nالمستخدم: {uid}\nالمهمة: #{task_id}\n"
                        f"/approve_{uid}_{task_id} أو /reject_{uid}_{task_id}")
            except sqlite3.IntegrityError:
                await q.message.reply_text("تم إرسال هذه المهمة من قبل.")
    elif data == "admin":
        if uid != ADMIN_ID:
            await q.edit_message_text(t(uid, "not_admin"))
        else:
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(t(uid, "add"), callback_data="admin_add")],
                [InlineKeyboardButton(t(uid, "list"), callback_data="admin_list")],
                [InlineKeyboardButton(t(uid, "pending"), callback_data="admin_pending")],
                [InlineKeyboardButton("🎟️ إنشاء كود برومو", callback_data="admin_promo_menu")],
                [InlineKeyboardButton("💎 إدارة نقاط المستخدمين", callback_data="admin_points")],
                [InlineKeyboardButton("📩 بلاغات المستخدمين", callback_data="admin_reports")],
                [InlineKeyboardButton("💡 اقتراحات المستخدمين", callback_data="admin_suggestions")],
                [InlineKeyboardButton("📦 إعلانات السوق المعلقة", callback_data="market_pending")],
                [InlineKeyboardButton("🛍️ إدارة أقسام المتجر", callback_data="admin_store_sections")],
                [InlineKeyboardButton("👁️ معاينة الاشتراك الإجباري", callback_data="preview_subscription")],
                [InlineKeyboardButton("👥 عدد المستخدمين", callback_data="admin_user_count")],
            ])
            await q.edit_message_text(t(uid, "admin"), reply_markup=kb)
    elif data == "admin_store_sections":
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
        else:
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("➕ إضافة قسم", callback_data="admin_store_add")],
                [InlineKeyboardButton("🗑️ حذف قسم", callback_data="admin_store_delete")],
                [InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="admin")]
            ])
            await q.edit_message_text(
                "🛍️ إدارة أقسام المتجر",
                reply_markup=kb
            )

    elif data == "admin_store_add":
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
        else:
            context.user_data["awaiting_store_name"] = True
            await q.edit_message_text("✏️ أرسل اسم القسم الجديد.")

    elif data == "admin_store_delete":
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
        else:
            sections = con.execute(
                "SELECT id, name FROM store_sections ORDER BY id"
            ).fetchall()
            rows = [
                [InlineKeyboardButton(
                    f"🗑️ {name}",
                    callback_data=f"store_delete_{section_id}"
                )]
                for section_id, name in sections
            ]
            rows.append([
                InlineKeyboardButton("🔙 رجوع", callback_data="admin_store_sections")
            ])
            await q.edit_message_text(
                "اختر القسم الذي تريد حذفه:",
                reply_markup=InlineKeyboardMarkup(rows)
            )

    elif data.startswith("store_delete_"):
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
        else:
            try:
                section_id = int(data.split("_")[-1])
                con.execute("DELETE FROM store_sections WHERE id=?", (section_id,))
                con.commit()
                await q.edit_message_text(
                    "✅ تم حذف القسم.",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("🔙 إدارة المتجر", callback_data="admin_store_sections")
                    ]])
                )
            except ValueError:
                await q.answer("رقم القسم غير صحيح.", show_alert=True)

    elif data == "admin_reports":
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
        else:
            reports = con.execute(
                "SELECT id, user_id, full_name, username, report, created_at, status "
                "FROM user_reports ORDER BY id DESC LIMIT 5"
            ).fetchall()
            if not reports:
                await q.edit_message_text(
                    "📩 لا توجد بلاغات من المستخدمين حتى الآن.",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="admin")
                    ]])
                )
            else:
                for rid, sender_id, name, username, body, created, status in reports:
                    state = "🟡 قيد المراجعة" if status == "pending" else "✅ تمت المراجعة"
                    msg = (
                        f"📩 بلاغ رقم #{rid}\n"
                        f"👤 المرسل: {name}\n"
                        f"🆔 الآيدي: {sender_id}\n"
                        f"🔗 المستخدم: @{username if username else 'غير متوفر'}\n"
                        f"🕒 التاريخ: {created}\n"
                        f"📌 الحالة: {state}\n"
                        "━━━━━━━━━━━━━━━━━━\n"
                        f"📝 المشكلة:\n{body[:1800]}"
                    )
                    await q.message.reply_text(msg)
                await q.message.reply_text(
                    "📩 هذه أحدث 5 بلاغات.",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="admin")
                    ]])
                )
    elif data == "admin_suggestions":
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
        else:
            suggestions = con.execute(
                "SELECT id, user_id, full_name, username, suggestion, created_at, status "
                "FROM user_suggestions ORDER BY id DESC LIMIT 5"
            ).fetchall()
            if not suggestions:
                await q.edit_message_text(
                    "💡 لا توجد اقتراحات حتى الآن.",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="admin")
                    ]])
                )
            else:
                for sid, sender_id, name, username, body, created, status in suggestions:
                    state = "🟡 قيد المراجعة" if status == "pending" else "✅ تمت المراجعة"
                    msg = (
                        f"💡 اقتراح رقم #{sid}\n"
                        f"👤 المرسل: {name}\n"
                        f"🆔 الآيدي: {sender_id}\n"
                        f"🔗 المستخدم: @{username if username else 'غير متوفر'}\n"
                        f"🕒 التاريخ: {created}\n"
                        f"📌 الحالة: {state}\n"
                        "━━━━━━━━━━━━━━━━━━\n"
                        f"📝 الاقتراح:\n{body[:1800]}"
                    )
                    await q.message.reply_text(msg)
                await q.message.reply_text(
                    "💡 هذه أحدث 5 اقتراحات.",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="admin")
                    ]])
                )
    elif data == "admin_points":
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
        else:
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("➕ إضافة نقاط لمستخدم", callback_data="admin_points_add")],
                [InlineKeyboardButton("➖ خصم نقاط من مستخدم", callback_data="admin_points_remove")],
                [InlineKeyboardButton("👥 عرض المستخدمين وأرصدتهم", callback_data="admin_points_list")],
                [InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="admin")]
            ])
            await q.edit_message_text("💎 إدارة نقاط المستخدمين", reply_markup=kb)
    elif data in ("admin_points_add", "admin_points_remove"):
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
        else:
            action = "add" if data == "admin_points_add" else "remove"
            context.user_data["admin_points_action"] = action
            context.user_data["awaiting_admin_points_user"] = True
            await q.message.reply_text(
                "🆔 أرسل معرّف المستخدم الذي تريد "
                + ("إضافة النقاط إليه." if action == "add" else "خصم النقاط منه.")
            )
    elif data == "admin_points_list":
        if uid != ADMIN_ID:
            await q.answer("هذه الخاصية للمدير فقط.", show_alert=True)
        else:
            rows = con.execute(
                "SELECT user_id, points FROM users ORDER BY user_id LIMIT 50"
            ).fetchall()
            if not rows:
                await q.message.reply_text("لا يوجد مستخدمون مسجلون.")
            else:
                lines = ["👥 المستخدمون وأرصدتهم:", ""]
                for user_id, points in rows:
                    lines.append(f"🆔 {user_id} — 💎 {points:g} نقطة")
                await q.message.reply_text("\n".join(lines))
    elif data == "admin_promo_menu":
        if uid == ADMIN_ID:
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("🎲 توليد كود عشوائي", callback_data="promo_random")],
                [InlineKeyboardButton("✍️ إنشاء كود يدوي", callback_data="admin_promo")],
                [InlineKeyboardButton("📋 عرض الأكواد", callback_data="promo_list")],
                [InlineKeyboardButton("🔙 لوحة الإدارة", callback_data="admin")]
            ])
            await q.edit_message_text("🎟️ إدارة أكواد البرومو", reply_markup=kb)
    elif data == "promo_random":
        if uid == ADMIN_ID:
            import secrets
            code = "MZ" + secrets.token_hex(4).upper()
            context.user_data["promo_code_draft"] = code
            context.user_data["awaiting_promo_points"] = True
            await q.message.reply_text(
                f"🎲 تم توليد الكود: {code}\n💎 أرسل عدد النقاط التي يمنحها:"
            )
    elif data == "admin_promo":
        if uid == ADMIN_ID:
            context.user_data["awaiting_promo_code"] = True
            await q.message.reply_text("🎟️ أرسل اسم كود البرومو:")
    elif data == "promo_list":
        if uid == ADMIN_ID:
            rows = con.execute("""
                SELECT code, points, active, expires_at, max_uses,
                       (SELECT COUNT(*) FROM promo_uses WHERE promo_uses.code=promo_codes.code)
                FROM promo_codes ORDER BY rowid DESC LIMIT 30
            """).fetchall()
            if not rows:
                await q.message.reply_text("لا توجد أكواد برومو.")
            else:
                for code, points, active, expiry, maximum, used in rows:
                    status = "🟢 فعال" if active else "⚪ متوقف"
                    limit = str(maximum) if maximum is not None else "بلا حد"
                    kb = InlineKeyboardMarkup([[
                        InlineKeyboardButton(
                            "⏸️ إيقاف الكود" if active else "▶️ تفعيل الكود",
                            callback_data="promo_toggle_" + code
                        )
                    ]])
                    await q.message.reply_text(
                        f"🎟️ {code} | {points:g} نقطة\n"
                        f"{status} | الاستخدام: {used}/{limit}\n"
                        f"الانتهاء: {expiry or 'بلا انتهاء'}",
                        reply_markup=kb
                    )
    elif data.startswith("promo_toggle_"):
        if uid == ADMIN_ID:
            code = data[len("promo_toggle_"):]
            row = con.execute(
                "SELECT active FROM promo_codes WHERE code=?", (code,)
            ).fetchone()
            if row:
                new_status = 0 if row[0] else 1
                con.execute(
                    "UPDATE promo_codes SET active=? WHERE code=?",
                    (new_status, code)
                )
                con.commit()
                status = "تم تفعيل الكود ✅" if new_status else "تم إيقاف الكود ⏸️"
                await q.answer(status, show_alert=True)
            else:
                await q.answer("الكود غير موجود.", show_alert=True)
    elif data == "market_pending":
        if uid != ADMIN_ID:
            await q.answer("غير مسموح.", show_alert=True)
            return
        rows = con.execute(
            "SELECT id, seller_id, seller_username, category, ad_type, description, photo_file_id FROM market_ads WHERE status='pending' ORDER BY id"
        ).fetchall()
        if not rows:
            await q.message.reply_text("📦 لا توجد إعلانات معلقة.")
        for ad_id, seller_id, username, category, ad_type, description, photo_id in rows:
            categories = {
                "account_google": "Google Play Points الأمريكية",
                "account_pes": "بيس",
                "account_ff": "فري فاير"
            }
            kind = "بيع" if ad_type == "sell" else "تبادل"
            caption = (
                f"📦 إعلان رقم #{ad_id}\n"
                f"الفئة: {categories.get(category, category)}\n"
                f"العملية: {kind}\n"
                f"البائع: @{username}\n"
                f"المعرف: {seller_id}\n\n{description}"
            )
            kb = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("✅ موافقة", callback_data=f"market_approve_{ad_id}"),
                    InlineKeyboardButton("❌ رفض", callback_data=f"market_reject_{ad_id}")
                ]
            ])
            await q.message.reply_photo(
                photo=photo_id, caption=caption, reply_markup=kb
            )

    elif data.startswith("market_contact_"):
        ad_id = int(data.rsplit("_", 1)[1])
        con.execute("BEGIN IMMEDIATE")
        ad = con.execute(
            "SELECT seller_id, seller_username FROM market_ads WHERE id=? AND status='active'",
            (ad_id,)
        ).fetchone()
        if not ad:
            con.rollback()
            await q.answer("الإعلان غير متوفر.", show_alert=True)
            return
        seller_id, username = ad
        if seller_id == uid:
            con.rollback()
            await q.answer("لا يمكنك التواصل مع إعلانك الخاص.", show_alert=True)
            return
        already = con.execute(
            "SELECT 1 FROM market_contacts WHERE buyer_id=? AND ad_id=?",
            (uid, ad_id)
        ).fetchone()
        if already:
            con.rollback()
            await q.answer("خصمت نقطة التواصل لهذا الإعلان سابقاً.", show_alert=True)
            return
        balance = con.execute(
            "SELECT points FROM users WHERE user_id=?", (uid,)
        ).fetchone()
        if not balance or balance[0] < 1:
            con.rollback()
            await q.answer("تحتاج إلى نقطة واحدة للتواصل.", show_alert=True)
            return
        con.execute(
            "INSERT INTO market_contacts(buyer_id, ad_id, contacted_at) VALUES(?, ?, ?)",
            (uid, ad_id, datetime.now(timezone.utc).isoformat())
        )
        con.execute(
            "UPDATE users SET points=points-1 WHERE user_id=?", (uid,)
        )
        con.commit()
        await q.answer("تم خصم نقطة واحدة.")
        contact_link = (
            f"https://t.me/{username}" if username
            else f"tg://user?id={seller_id}"
        )
        await q.message.reply_text(
            f"📩 للتواصل مع البائع: {contact_link}\n"
            "💎 تم خصم نقطة واحدة."
        )

    elif data.startswith("market_approve_") or data.startswith("market_reject_"):
        if uid != ADMIN_ID:
            await q.answer("غير مسموح.", show_alert=True)
            return
        approve = data.startswith("market_approve_")
        ad_id = int(data.rsplit("_", 1)[1])
        row = con.execute(
            "SELECT seller_id, status FROM market_ads WHERE id=?", (ad_id,)
        ).fetchone()
        if not row or row[1] != "pending":
            await q.answer("الإعلان غير موجود أو تمت مراجعته.", show_alert=True)
            return
        seller_id = row[0]
        new_status = "active" if approve else "rejected"
        con.execute(
            "UPDATE market_ads SET status=? WHERE id=? AND status='pending'",
            (new_status, ad_id)
        )
        if not approve:
            con.execute(
                "UPDATE users SET points=points+1 WHERE user_id=?", (seller_id,)
            )
        con.commit()
        result = "تمت الموافقة على الإعلان ونشره ✅" if approve else "تم رفض الإعلان وإرجاع نقطة النشر للبائع."
        await q.edit_message_caption(caption=(q.message.caption or "") + "\n\n" + result)
        try:
            await context.bot.send_message(
                seller_id,
                "✅ تمت الموافقة على إعلانك وأصبح متاحاً." if approve
                else "❌ تم رفض إعلانك وإرجاع نقطة النشر إلى رصيدك."
            )
        except Exception:
            pass

    elif data == "admin_add":
        if uid == ADMIN_ID:
            context.user_data["awaiting_task"] = True
            await q.message.reply_text(t(uid, "ask_task"))
    elif data == "admin_list":
        if uid == ADMIN_ID:
            rows = con.execute("SELECT id, description, active FROM tasks ORDER BY id DESC LIMIT 50").fetchall()
            msg = "\n".join(f"#{i} {'🟢' if active else '⚪'} {desc}" for i, desc, active in rows) or "لا توجد مهام."
            await q.message.reply_text(msg)
    elif data == "admin_pending":
        if uid == ADMIN_ID:
            rows = con.execute("SELECT id,user_id,task_id FROM submissions WHERE status='pending' ORDER BY id LIMIT 30").fetchall()
            if not rows:
                await q.message.reply_text(t(uid, "pending_none"))
            for sid, user_id, task_id in rows:
                await q.message.reply_text(f"طلب #{sid} | المستخدم {user_id} | المهمة #{task_id}\n"
                    f"/approve_{user_id}_{task_id} أو /reject_{user_id}_{task_id}")
    con.close()


async def qr_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("awaiting_market_photo"):
        context.user_data["market_photo_id"] = update.message.photo[-1].file_id
        context.user_data["awaiting_market_photo"] = False
        context.user_data["awaiting_market_description"] = True
        await update.message.reply_text(
            "📝 أرسل وصف الإعلان الآن.\n"
            "لا تضع كلمة مرور أو رمز تحقق."
        )
        return

    if not context.user_data.get("awaiting_qr_scan"):
        return

    context.user_data["awaiting_qr_scan"] = False
    uid = update.effective_user.id

    con = db()
    try:
        row = con.execute(
            "SELECT points FROM users WHERE user_id=?", (uid,)
        ).fetchone()
    finally:
        con.close()

    if not row or row[0] < 1:
        await update.message.reply_text(
            "❌ تحتاج إلى نقطة واحدة لاستخدام قارئ QR."
        )
        return

    try:
        photo = update.message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
        image_data = BytesIO()
        await file.download_to_memory(out=image_data)
        image_data.seek(0)

        results = zxingcpp.read_barcodes(Image.open(image_data))

        if not results:
            await update.message.reply_text(
                "❌ لم أجد أي رمز QR في الصورة. لم تُخصم أي نقطة."
            )
            return

        reports = []
        for i, result in enumerate(results, 1):
            value = result.text.strip()
            parsed = urlparse(value)
            warnings = []

            if parsed.scheme in ("http", "https") and parsed.hostname:
                host = parsed.hostname.lower()

                if parsed.scheme != "https":
                    warnings.append("الرابط لا يستخدم HTTPS.")
                if parsed.username or parsed.password:
                    warnings.append("الرابط يحتوي على بيانات دخول.")
                if any(part.startswith("xn--") for part in host.split(".")):
                    warnings.append("اسم النطاق قد يخفي حروفاً متشابهة.")
                if host in ("bit.ly", "tinyurl.com", "t.co", "cutt.ly"):
                    warnings.append("الرابط مختصر ويخفي الوجهة.")

                try:
                    ipaddress.ip_address(host)
                    warnings.append("الرابط يستخدم عنوان IP.")
                except ValueError:
                    pass

            if parsed.scheme in ("http", "https") and parsed.hostname:
                content_label = "🔗 الرابط:"
            else:
                content_label = "📝 النص:"

            status = ""
            if warnings:
                status = "\n⚠️ علامات تستحق الحذر:\n" + "\n".join(
                    "• " + w for w in warnings
                )

            reports.append(
                f"📷 الرمز رقم {i}\n"
                f"{content_label}\n{value[:1000]}"
                f"{status}"
            )

        await update.message.reply_text(
            f"✅ تم العثور على {len(results)} رمز QR\n\n"
            + "\n\n".join(reports)
            + "\n\n🛡️ لم يتم فتح أي رابط تلقائياً."
        )

    except Exception:
        await update.message.reply_text(
            "❌ حدث خطأ أثناء قراءة الصورة أو إرسال التقرير. لم تُخصم أي نقطة."
        )
        return

    con = db()
    try:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            "SELECT points FROM users WHERE user_id=?", (uid,)
        ).fetchone()

        if not row or row[0] < 1:
            con.rollback()
            await update.message.reply_text(
                "⚠️ أُرسل التقرير، لكن الرصيد لم يعد كافياً لخصم النقطة."
            )
            return

        con.execute(
            "UPDATE users SET points=points-1 WHERE user_id=?", (uid,)
        )
        con.execute(
            """INSERT INTO points_history
            (user_id, admin_id, amount, transaction_type, reason, created_at)
            VALUES (?, NULL, -1, 'service', ?, ?)""",
            (uid, "قارئ QR", datetime.now(timezone.utc).isoformat())
        )
        con.commit()
    except Exception:
        con.rollback()
        await update.message.reply_text(
            "⚠️ أُرسل التقرير، لكن تعذّر تسجيل خصم النقطة. أبلغ المدير."
        )
    finally:
        con.close()


async def text_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id

    if context.user_data.get("awaiting_translation_text"):
        original = (update.message.text or "").strip()
        if not original:
            await update.message.reply_text("❌ أرسل نصاً صالحاً للترجمة.")
            return
        if len(original) > 3500:
            await update.message.reply_text("❌ النص طويل جداً. أرسل نصاً لا يتجاوز 3500 حرف.")
            return
        try:
            source = await asyncio.to_thread(detect, original)
        except Exception:
            await update.message.reply_text("❌ لم أتمكن من تحديد لغة النص. أرسل نصاً أوضح.")
            return

        if source not in ("ar", "en", "fr"):
            await update.message.reply_text(
                "❌ اللغات المدعومة هي العربية والإنجليزية والفرنسية فقط. أرسل نصاً بإحدى هذه اللغات."
            )
            return

        context.user_data["translation_text"] = original
        context.user_data["translation_source"] = source
        context.user_data.pop("awaiting_translation_text", None)

        targets = {
            "ar": [("🇬🇧 الإنجليزية", "en"), ("🇫🇷 الفرنسية", "fr")],
            "en": [("🇸🇦 العربية", "ar"), ("🇫🇷 الفرنسية", "fr")],
            "fr": [("🇸🇦 العربية", "ar"), ("🇬🇧 الإنجليزية", "en")],
        }
        keyboard = [
            [InlineKeyboardButton(label, callback_data=f"translate_to_{code}")]
            for label, code in targets[source]
        ]
        await update.message.reply_text(
            "✅ تم تحديد لغة النص. اختر اللغة التي تريد الترجمة إليها:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    if context.user_data.get("awaiting_store_name"):
        if uid != ADMIN_ID:
            context.user_data.pop("awaiting_store_name", None)
            return
        name = (update.message.text or "").strip()
        if not name or len(name) > 50:
            await update.message.reply_text("❌ أرسل اسماً صحيحاً لا يتجاوز 50 حرفاً.")
            return
        context.user_data["new_store_name"] = name
        context.user_data.pop("awaiting_store_name", None)
        context.user_data["awaiting_store_url"] = True
        await update.message.reply_text("🔗 أرسل رابط القسم، ويجب أن يبدأ بـ https:// أو http://")
        return

    if context.user_data.get("awaiting_store_url"):
        if uid != ADMIN_ID:
            context.user_data.pop("awaiting_store_url", None)
            context.user_data.pop("new_store_name", None)
            return
        url = (update.message.text or "").strip()
        if not url.startswith(("https://", "http://")):
            await update.message.reply_text("❌ الرابط غير صحيح. أرسله مع https:// أو http://")
            return
        name = context.user_data.get("new_store_name")
        if not name:
            context.user_data.pop("awaiting_store_url", None)
            await update.message.reply_text("انتهت عملية الإضافة. ابدأ من لوحة الإدارة مجدداً.")
            return
        con = db()
        try:
            con.execute(
                "INSERT INTO store_sections (name, url) VALUES (?, ?)",
                (name, url)
            )
            con.commit()
            await update.message.reply_text(
                f"✅ تمت إضافة قسم {name} إلى المتجر."
            )
            context.user_data.pop("awaiting_store_url", None)
            context.user_data.pop("new_store_name", None)
        except Exception:
            con.rollback()
            await update.message.reply_text("⚠️ تعذّرت إضافة القسم.")
        finally:
            con.close()
        return

    if context.user_data.get("awaiting_bot_suggestion"):
        suggestion = (update.message.text or "").strip()
        if not suggestion:
            await update.message.reply_text("❌ يرجى كتابة اقتراحك.")
            return

        user = update.effective_user
        con = db()
        try:
            con.execute(
                "INSERT INTO user_suggestions "
                "(user_id, full_name, username, suggestion, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (uid, user.full_name, user.username, suggestion,
                 datetime.now(timezone.utc).isoformat())
            )
            con.commit()
            context.user_data.pop("awaiting_bot_suggestion", None)

            username = f"@{user.username}" if user.username else "غير متوفر"
            notice = (
                "💡 اقتراح جديد لتطوير البوت\n"
                "━━━━━━━━━━━━━━━━━━\n"
                f"👤 الاسم: {user.full_name}\n"
                f"🆔 الآيدي: {uid}\n"
                f"🔗 المستخدم: {username}\n"
                "━━━━━━━━━━━━━━━━━━\n"
                f"📝 الاقتراح:\n{suggestion}"
            )
            try:
                await context.bot.send_message(chat_id=ADMIN_ID, text=notice)
            except Exception:
                pass

            await update.message.reply_text(
                "✅ تم حفظ اقتراحك وإرساله إلى إدارة البوت. شكراً لمساهمتك! ❤️",
                reply_markup=back_keyboard()
            )
        except Exception:
            con.rollback()
            await update.message.reply_text(
                "⚠️ تعذّر حفظ الاقتراح حالياً. حاول مرة أخرى.",
                reply_markup=back_keyboard()
            )
        finally:
            con.close()
        return

    if context.user_data.get("awaiting_report_problem"):
        report = (update.message.text or "").strip()
        if not report:
            await update.message.reply_text("❌ يرجى كتابة وصف المشكلة.")
            return

        user = update.effective_user
        username = f"@{user.username}" if user.username else "غير متوفر"
        report_text = (
            "🛠️ بلاغ جديد عن مشكلة\n"
            "━━━━━━━━━━━━━━━━━━\n"
            f"👤 الاسم: {user.full_name}\n"
            f"🆔 الآيدي: {uid}\n"
            f"🔗 اسم المستخدم: {username}\n"
            "━━━━━━━━━━━━━━━━━━\n"
            f"📝 المشكلة:\n{report}"
        )

        con = db()
        try:
            con.execute(
                "INSERT INTO user_reports (user_id, full_name, username, report, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (uid, user.full_name, user.username, report,
                 datetime.now(timezone.utc).isoformat())
            )
            con.commit()
            context.user_data.pop("awaiting_report_problem", None)
            try:
                await context.bot.send_message(chat_id=ADMIN_ID, text=report_text)
            except Exception:
                pass
            await update.message.reply_text(
                "✅ تم حفظ بلاغك وإرساله إلى إدارة البوت. شكراً لمساعدتنا! ❤️",
                reply_markup=back_keyboard()
            )
        except Exception:
            con.rollback()
            await update.message.reply_text(
                "⚠️ تعذّر حفظ البلاغ حالياً. حاول مرة أخرى.",
                reply_markup=back_keyboard()
            )
        finally:
            con.close()
        return


    if context.user_data.get("awaiting_chat_full_phone"):
        phone = (update.message.text or "").strip()
        phone = phone.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")

        if not phone.startswith("+"):
            await update.message.reply_text("❌ أرسل الرقم مع رمز +، مثال: +213555123456")
            return

        full_number = phone[1:]
        if not full_number.isdigit() or not 7 <= len(full_number) <= 15 or full_number.startswith("0"):
            await update.message.reply_text("❌ الرقم الدولي غير صحيح. تحقق منه وأعد إرساله.")
            return

        context.user_data.pop("awaiting_chat_full_phone", None)
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("💚 فتح واتساب", url=f"https://wa.me/{full_number}")],
            [InlineKeyboardButton("🔵 فتح تيليجرام", url=f"tg://resolve?phone={full_number}")],
            [InlineKeyboardButton("🔙 الرجوع للخلف", callback_data="back")]
        ])
        await update.message.reply_text(
            "✅ تم إنشاء روابط الدردشة!\n\n"
            f"📱 الرقم الدولي: +{full_number}\n"
            "اختر التطبيق الذي تريد فتحه.",
            reply_markup=keyboard
        )
        return

    if context.user_data.get("awaiting_telegram_search_id"):
        target_text = (update.message.text or "").strip()
        if not target_text.isdigit() or not 4 <= len(target_text) <= 20:
            await update.message.reply_text("❌ أرسل آيدي تيليجرام رقمي صحيح.")
            return

        target_id = int(target_text)
        con = db()
        user = con.execute(
            "SELECT user_id, lang, points FROM users WHERE user_id=?",
            (target_id,)
        ).fetchone()
        con.close()

        if not user:
            await update.message.reply_text(
                "❌ هذا الحساب غير مسجل في البوت."
            )
            return

        context.user_data.pop("awaiting_telegram_search_id", None)

        try:
            chat = await context.bot.get_chat(target_id)
            first_name = getattr(chat, "first_name", None) or "غير متوفر"
            last_name = getattr(chat, "last_name", None) or ""
            username = getattr(chat, "username", None)
            bio = getattr(chat, "bio", None)
            is_bot = getattr(chat, "is_bot", None)

            account_type = (
                "🤖 بوت" if is_bot is True
                else "👤 مستخدم" if is_bot is False
                else "غير متاح من تيليجرام"
            )

            info = (
                "🔎 نتائج البحث عن حساب تيليجرام\n"
                "━━━━━━━━━━━━━━━━━━\n"
                f"🆔 الآيدي: {target_id}\n"
                f"👤 الاسم: {first_name} {last_name}\n"
                f"🔗 اسم المستخدم: @{username if username else 'غير متوفر'}\n"
                f"📂 نوع الحساب: {account_type}\n"
                f"💰 رصيد النقاط في البوت: {user[2]}\n"
                f"📝 النبذة: {bio if bio else 'غير متوفرة'}\n"
                "━━━━━━━━━━━━━━━━━━"
            )

            try:
                photos = await context.bot.get_user_profile_photos(
                    target_id, limit=1
                )
                if photos.total_count:
                    await update.message.reply_photo(
                        photo=photos.photos[0][-1].file_id
                    )
            except Exception:
                pass

            await update.message.reply_text(
                info,
                reply_markup=back_keyboard()
            )

        except Exception:
            await update.message.reply_text(
                "⚠️ الحساب مسجل في البوت، لكن تعذّر جلب معلوماته من تيليجرام.",
                reply_markup=back_keyboard()
            )
        return

    if context.user_data.get("awaiting_admin_points_user"):
        if uid != ADMIN_ID:
            context.user_data.clear()
            return
        target_text = (update.message.text or "").strip()
        if not target_text.isdigit() or not 4 <= len(target_text) <= 20:
            await update.message.reply_text("❌ أرسل معرّفاً رقمياً صحيحاً.")
            return
        target_id = int(target_text)
        con = db()
        user = con.execute(
            "SELECT user_id FROM users WHERE user_id=?", (target_id,)
        ).fetchone()
        con.close()
        if not user:
            await update.message.reply_text("❌ هذا المستخدم غير مسجل في البوت. أرسل معرّفاً آخر.")
            return
        context.user_data["admin_points_target"] = target_id
        context.user_data.pop("awaiting_admin_points_user", None)
        context.user_data["awaiting_admin_points_amount"] = True
        await update.message.reply_text("💎 أرسل عدد النقاط المراد إضافتها أو خصمها.")
        return

    if context.user_data.get("awaiting_admin_points_amount"):
        if uid != ADMIN_ID:
            context.user_data.clear()
            return
        amount_text = (update.message.text or "").strip().replace(",", ".")
        try:
            amount = float(amount_text)
        except ValueError:
            await update.message.reply_text("❌ أرسل رقماً صحيحاً.")
            return
        if not 0 < amount <= 1000000 or not amount < float("inf"):
            await update.message.reply_text("❌ يجب أن يكون العدد أكبر من صفر ولا يتجاوز مليون نقطة.")
            return

        target_id = context.user_data.get("admin_points_target")
        action = context.user_data.get("admin_points_action")
        con = db()
        try:
            con.commit()
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (target_id,)
            ).fetchone()
            if not row:
                con.rollback()
                await update.message.reply_text("❌ المستخدم غير موجود.")
                return
            balance = float(row[0])
            if action == "remove" and balance < amount:
                con.rollback()
                await update.message.reply_text(
                    f"❌ رصيد المستخدم غير كافٍ. رصيده الحالي: {balance:g} نقطة."
                )
                return

            change = amount if action == "add" else -amount
            con.execute(
                "UPDATE users SET points=points+? WHERE user_id=?",
                (change, target_id)
            )
            con.execute(
                """INSERT INTO points_history
                (user_id, admin_id, amount, transaction_type, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    target_id, uid, change,
                    "admin_add" if action == "add" else "admin_remove",
                    "تعديل رصيد بواسطة المدير",
                    datetime.now(timezone.utc).isoformat()
                )
            )
            con.commit()
            context.user_data.pop("awaiting_admin_points_amount", None)
            context.user_data.pop("admin_points_target", None)
            context.user_data.pop("admin_points_action", None)
            new_balance = balance + change
            await update.message.reply_text(
                f"✅ تم {'إضافة' if action == 'add' else 'خصم'} {amount:g} نقطة.\n"
                f"🆔 المستخدم: {target_id}\n"
                f"💎 الرصيد الجديد: {new_balance:g} نقطة."
            )
        except Exception:
            con.rollback()
            await update.message.reply_text("❌ حدث خطأ، لم يتم تعديل الرصيد.")
        finally:
            con.close()
        return

    if context.user_data.get("awaiting_video_link"):
        url = (update.message.text or "").strip()
        parsed = urlparse(url)
        allowed_hosts = (
            "youtube.com", "youtu.be", "instagram.com",
            "tiktok.com", "facebook.com", "fb.watch",
            "x.com", "twitter.com"
        )
        host = (parsed.hostname or "").lower().rstrip(".")

        if (
            parsed.scheme != "https"
            or not host
            or parsed.username
            or parsed.password
            or not any(host == domain or host.endswith("." + domain)
                       for domain in allowed_hosts)
        ):
            await update.message.reply_text(
                "❌ الرابط غير مدعوم. أرسل رابطاً آمناً من منصة مدعومة."
            )
            return

        con = db()
        try:
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()
        finally:
            con.close()

        if not row or row[0] < 1:
            await update.message.reply_text(
                "❌ تحتاج إلى نقطة واحدة لاستخدام خدمة تحميل الفيديو."
            )
            context.user_data.pop("awaiting_video_link", None)
            return

        context.user_data.pop("awaiting_video_link", None)
        await update.message.reply_text("⏳ جارٍ تجهيز الفيديو...")

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                options = {
                    "format": "best[ext=mp4][filesize<45M]/best[filesize<45M]",
                    "outtmpl": os.path.join(temp_dir, "video.%(ext)s"),
                    "noplaylist": True,
                    "max_filesize": 45 * 1024 * 1024,
                    "quiet": True,
                    "no_warnings": True,
                    "socket_timeout": 20,
                }

                def download_video():
                    with yt_dlp.YoutubeDL(options) as ydl:
                        ydl.download([url])

                await asyncio.to_thread(download_video)
                files = [
                    os.path.join(temp_dir, name)
                    for name in os.listdir(temp_dir)
                    if os.path.isfile(os.path.join(temp_dir, name))
                ]

                if not files:
                    raise RuntimeError("لم يتم العثور على ملف فيديو.")

                with open(files[0], "rb") as video:
                    await update.message.reply_video(
                        video=video,
                        caption="✅ تم تجهيز الفيديو."
                    )
        except Exception:
            await update.message.reply_text(
                "❌ تعذر تنزيل أو إرسال الفيديو. لم تُخصم أي نقطة."
            )
            return

        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()

            if not row or row[0] < 1:
                con.rollback()
                await update.message.reply_text(
                    "⚠️ أُرسل الفيديو، لكن تعذر خصم النقطة لعدم كفاية الرصيد."
                )
                return

            con.execute(
                "UPDATE users SET points=points-1 WHERE user_id=?", (uid,)
            )
            con.execute(
                """INSERT INTO points_history
                (user_id, admin_id, amount, transaction_type, reason, created_at)
                VALUES (?, NULL, -1, 'service', ?, ?)""",
                (uid, "تحميل فيديو", datetime.now(timezone.utc).isoformat())
            )
            con.commit()
        except Exception:
            con.rollback()
            await update.message.reply_text(
                "⚠️ أُرسل الفيديو، لكن تعذر تسجيل خصم النقطة. أبلغ المدير."
            )
        finally:
            con.close()
        return

    if context.user_data.get("awaiting_create_qr"):
        content = (update.message.text or "").strip()
        if not content or len(content) > 2000:
            await update.message.reply_text("❌ أرسل نصاً أو رابطاً لا يتجاوز 2000 حرف.")
            return

        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()

            if not row or row[0] < 1:
                con.rollback()
                await update.message.reply_text("❌ تحتاج إلى نقطة واحدة لاستخدام هذه الخدمة.")
                return

            qr_image = qrcode.make(content)
            image_buffer = BytesIO()
            qr_image.save(image_buffer, format="PNG")
            image_buffer.seek(0)

            await update.message.reply_photo(
                photo=image_buffer,
                caption="✅ تم إنشاء رمز QR بنجاح."
            )

            con.execute(
                "UPDATE users SET points=points-1 WHERE user_id=?",
                (uid,)
            )
            con.execute(
                """INSERT INTO points_history
                (user_id, admin_id, amount, transaction_type, reason, created_at)
                VALUES (?, NULL, -1, 'service', ?, ?)""",
                (uid, "إنشاء رمز QR", datetime.now(timezone.utc).isoformat())
            )
            con.commit()
        except Exception:
            con.rollback()
            await update.message.reply_text("❌ تعذر إكمال الخدمة، ولم يُسجل خصم النقطة.")
        finally:
            con.close()
            context.user_data.pop("awaiting_create_qr", None)
        return

    if context.user_data.get("awaiting_market_description"):
        description = (update.message.text or "").strip()
        if len(description) < 5 or len(description) > 1000:
            await update.message.reply_text("❌ أرسل وصفاً من 5 إلى 1000 حرف.")
            return

        user = update.effective_user
        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()
            if not row or row[0] < 1:
                con.rollback()
                await update.message.reply_text("❌ تحتاج إلى نقطة واحدة لنشر الإعلان.")
                return

            con.execute(
                """INSERT INTO market_ads
                (seller_id, seller_username, category, ad_type,
                 description, photo_file_id, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)""",
                (uid, user.username, context.user_data["account_category"],
                 context.user_data["market_ad_type"], description,
                 context.user_data["market_photo_id"],
                 datetime.now(timezone.utc).isoformat())
            )
            con.execute(
                "UPDATE users SET points=points-1 WHERE user_id=?", (uid,)
            )
            con.commit()
        except Exception:
            con.rollback()
            await update.message.reply_text("❌ تعذر حفظ الإعلان. حاول مجدداً.")
            return
        finally:
            con.close()

        for key in ("awaiting_market_description", "market_photo_id",
                    "market_ad_type", "account_category"):
            context.user_data.pop(key, None)

        await update.message.reply_text(
            "✅ تم إرسال إعلانك إلى الإدارة للمراجعة.\n"
            "💎 تم خصم نقطة واحدة مقابل النشر."
        )
        return

    if context.user_data.get("awaiting_recovery_issue"):
        issue = (update.message.text or "").strip()
        if len(issue) < 5 or len(issue) > 1500:
            await update.message.reply_text("❌ اكتب وصفاً بين 5 و1500 حرف.")
            return

        now = datetime.now(timezone.utc).isoformat()
        con = db()
        cur = con.execute(
            "INSERT INTO recovery_requests(user_id, issue, created_at, updated_at) VALUES(?, ?, ?, ?)",
            (uid, issue, now, now)
        )
        request_id = cur.lastrowid
        con.commit()
        con.close()
        context.user_data["awaiting_recovery_issue"] = False

        user = update.effective_user
        username = "@" + user.username if user.username else "غير متوفر"
        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    f"🚨 طلب استرجاع حساب جديد رقم #{request_id}\n"
                    f"المستخدم: {user.full_name}\n"
                    f"المعرف: {uid}\n"
                    f"اسم المستخدم: {username}\n\n"
                    f"وصف المشكلة:\n{issue}"
                )
            )
        except Exception:
            pass

        await update.message.reply_text(
            f"✅ تم تسجيل طلبك رقم #{request_id}.\n"
            "تم حفظ وصف المشكلة وإرسال إشعار للإدارة. "
            "تابع معنا لمعرفة حالة الطلب. لا ترسل أي كلمة مرور أو رمز تحقق."
        )
        return


    if context.user_data.get("awaiting_user_promo"):
        promo_code = update.message.text.strip().upper()
        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            promo = con.execute(
                "SELECT points, active, expires_at, max_uses FROM promo_codes WHERE code=?",
                (promo_code,)
            ).fetchone()

            if not promo or not promo[1]:
                con.rollback()
                await update.message.reply_text("❌ الكود غير صحيح أو متوقف.")
            elif promo[2] and datetime.now(timezone.utc).isoformat() >= promo[2]:
                con.rollback()
                await update.message.reply_text("⏳ انتهت صلاحية هذا الكود.")
            else:
                used = con.execute(
                    "SELECT COUNT(*) FROM promo_uses WHERE code=?",
                    (promo_code,)
                ).fetchone()[0]

                if promo[3] is not None and used >= promo[3]:
                    con.rollback()
                    await update.message.reply_text("❌ وصل هذا الكود إلى الحد الأقصى للاستخدام.")
                else:
                    con.execute(
                        "INSERT INTO promo_uses(user_id, code, used_at) VALUES(?, ?, ?)",
                        (uid, promo_code, datetime.now(timezone.utc).isoformat())
                    )
                    con.execute(
                        "UPDATE users SET points=points+? WHERE user_id=?",
                        (promo[0], uid)
                    )
                    con.commit()
                    await update.message.reply_text(
                        f"🎉 تم تفعيل الكود! حصلت على {promo[0]:g} نقطة."
                    )

        except sqlite3.IntegrityError:
            con.rollback()
            await update.message.reply_text("⚠️ استعملت هذا الكود من قبل.")
        finally:
            con.close()
            context.user_data["awaiting_user_promo"] = False
        return

    if uid == ADMIN_ID and context.user_data.get("awaiting_promo_code"):
        code = update.message.text.strip().upper()
        if not code or len(code) > 40:
            await update.message.reply_text("❌ اسم الكود غير صالح.")
            return
        context.user_data["promo_code_draft"] = code
        context.user_data["awaiting_promo_code"] = False
        context.user_data["awaiting_promo_points"] = True
        await update.message.reply_text("💎 أرسل عدد النقاط التي يمنحها هذا الكود:")
        return

    if uid == ADMIN_ID and context.user_data.get("awaiting_promo_points"):
        try:
            points = float(update.message.text.strip())
            if not 0 < points <= 1000000:
                raise ValueError
        except ValueError:
            await update.message.reply_text("❌ أرسل رقماً موجباً صالحاً للنقاط.")
            return

        context.user_data["promo_points_draft"] = points
        context.user_data["awaiting_promo_points"] = False
        context.user_data["awaiting_promo_expiry"] = True
        await update.message.reply_text(
            "⏳ أرسل مدة صلاحية الكود بالأيام.\n0 = بلا انتهاء"
        )
        return

    if uid == ADMIN_ID and context.user_data.get("awaiting_promo_expiry"):
        try:
            days = int(update.message.text.strip())
            if not 0 <= days <= 3650:
                raise ValueError
        except ValueError:
            await update.message.reply_text("❌ أرسل عدداً من 0 إلى 3650.")
            return

        context.user_data["promo_expiry_draft"] = days
        context.user_data["awaiting_promo_expiry"] = False
        context.user_data["awaiting_promo_max"] = True
        await update.message.reply_text(
            "👥 أرسل الحد الأقصى لمرات استخدام الكود.\n0 = بلا حد"
        )
        return

    if uid == ADMIN_ID and context.user_data.get("awaiting_promo_max"):
        try:
            maximum = int(update.message.text.strip())
            if not 0 <= maximum <= 1000000:
                raise ValueError
        except ValueError:
            await update.message.reply_text("❌ أرسل عدداً من 0 إلى 1000000.")
            return

        from datetime import timedelta
        code = context.user_data.get("promo_code_draft")
        points = context.user_data.get("promo_points_draft")
        days = context.user_data.get("promo_expiry_draft")
        expiry = (
            (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
            if days else None
        )
        con = db()
        try:
            con.execute(
                "INSERT INTO promo_codes(code, points, expires_at, max_uses) VALUES(?, ?, ?, ?)",
                (code, points, expiry, maximum or None)
            )
            con.commit()
            await update.message.reply_text(
                f"✅ تم إنشاء الكود بنجاح: {code}\n"
                f"💎 النقاط: {points:g}\n"
                f"⏳ الصلاحية: {days or 'بلا انتهاء'} يوم\n"
                f"👥 الحد الأقصى: {maximum or 'بلا حد'}"
            )
        except sqlite3.IntegrityError:
            await update.message.reply_text("❌ هذا الكود موجود مسبقاً.")
        finally:
            con.close()
            for key in (
                "promo_code_draft", "promo_points_draft",
                "promo_expiry_draft", "awaiting_promo_max"
            ):
                context.user_data.pop(key, None)
        return

    if context.user_data.get("awaiting_repeat_text"):
        value = (update.message.text or "").strip()
        if not value or len(value) > 1000:
            await update.message.reply_text("❌ أرسل نصاً من 1 إلى 1000 حرف.")
            return

        context.user_data["repeat_text_value"] = value
        context.user_data.pop("awaiting_repeat_text", None)
        context.user_data["awaiting_repeat_count"] = True
        await update.message.reply_text(
            "🔢 أرسل عدد مرات التكرار من 1 إلى 300."
        )
        return

    if context.user_data.get("awaiting_repeat_count"):
        value = (update.message.text or "").strip()
        if not value.isdigit() or not 1 <= int(value) <= 300:
            await update.message.reply_text("❌ أرسل رقماً صحيحاً من 1 إلى 300.")
            return

        count = int(value)
        text = context.user_data.get("repeat_text_value", "")
        result = "\n".join([text] * count)

        if len(result) > 4000:
            await update.message.reply_text(
                "❌ النتيجة طويلة جداً. أرسل عدداً أقل حتى يمكن إرسالها في رسالة واحدة."
            )
            return

        context.user_data.pop("repeat_text_value", None)
        context.user_data.pop("awaiting_repeat_count", None)
        await update.message.reply_text("🔁 النتيجة:\n" + result)
        return

    if context.user_data.get("awaiting_decoration"):
        value = (update.message.text or "").strip()
        if not value or len(value) > 150:
            await update.message.reply_text("❌ أرسل نصاً من 1 إلى 150 حرفاً.")
            return

        context.user_data.pop("awaiting_decoration", None)
        styles = [
            f"꧁༺ {value} ༻꧂",
            f"『 {value} 』",
            f"【 {value} 】",
            f"〘 {value} 〙",
            f"★彡 {value} 彡★",
            f"✧･ﾟ: {value} :･ﾟ✧",
            f"♡ {value} ♡",
            f"♥ {value} ♥",
            f"ღ {value} ღ",
            f"❀ {value} ❀",
            f"༄ {value} ༄",
            f"♛ {value} ♛",
            f"♕ {value} ♕",
            f"◥ {value} ◤",
            f"乂 {value} 乂",
            f"ツ {value} ツ",
            f"メ {value} メ",
            f"亗 {value} 亗",
            f"꧁ {value} ꧂",
            f"༺★ {value} ★༻",
            f"◈ {value} ◈",
            f"彡 {value} 彡",
            f"⫷ {value} ⫸",
            f"๖ۣۜ {value} ๖ۣۜ",
            f"♬ {value} ♬",
            f"༒ {value} ༒",
            f"░▒▓ {value} ▓▒░",
            f"•°¯`•• {value} ••´¯°•",
            f"『ツ』 {value} 『ツ』",
            f"╰☆☆ {value} ☆☆╮",
        ]
        con = db()
        try:
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()
        finally:
            con.close()

        if not row or row[0] < 1:
            await update.message.reply_text(
                "❌ تحتاج إلى نقطة واحدة لاستخدام هذه الخدمة."
            )
            return

        try:
            await update.message.reply_text(
                "✨ زخارفك جاهزة! اختر الشكل الذي يعجبك:\n\n"
                + "\n".join(f"{i}. {style}" for i, style in enumerate(styles, 1))
            )
        except Exception:
            await update.message.reply_text(
                "❌ تعذّر إرسال الزخارف، ولم تُخصم أي نقطة."
            )
            return

        context.user_data.pop("awaiting_decoration", None)

        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()

            if not row or row[0] < 1:
                con.rollback()
                await update.message.reply_text(
                    "⚠️ أُرسلت الزخارف، لكن الرصيد لم يعد كافياً لخصم النقطة."
                )
                return

            con.execute(
                "UPDATE users SET points=points-1 WHERE user_id=?", (uid,)
            )
            con.execute(
                """INSERT INTO points_history
                (user_id, admin_id, amount, transaction_type, reason, created_at)
                VALUES (?, NULL, -1, 'service', ?, ?)""",
                (uid, "زخرفة النصوص", datetime.now(timezone.utc).isoformat())
            )
            con.commit()
        except Exception:
            con.rollback()
            await update.message.reply_text(
                "⚠️ أُرسلت الزخارف، لكن تعذّر تسجيل خصم النقطة. أبلغ المدير."
            )
        finally:
            con.close()
        return

    if context.user_data.get("awaiting_instagram"):
        value = (update.message.text or "").strip().strip("/")

        if value.startswith("@"):
            username = value[1:]
        elif "://" in value:
            parsed = urlparse(value)
            if parsed.hostname not in ("instagram.com", "www.instagram.com"):
                await update.message.reply_text("❌ أرسل رابط إنستغرام صحيحاً أو اسم المستخدم.")
                return
            username = parsed.path.strip("/").split("/")[0]
        else:
            username = value

        if (not username or len(username) > 30 or
                not all(c.isalnum() or c in "._" for c in username)):
            await update.message.reply_text("❌ اسم المستخدم أو الرابط غير صالح.")
            return

        con = db()
        try:
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()
        finally:
            con.close()

        if not row or row[0] < 1:
            await update.message.reply_text("❌ تحتاج إلى نقطة واحدة لاستخدام هذه الخدمة.")
            context.user_data.pop("awaiting_instagram", None)
            return

        context.user_data.pop("awaiting_instagram", None)
        await update.message.reply_text("🔎 جارٍ جلب المعلومات العامة للحساب...")

        try:
            loader = instaloader.Instaloader()
            profile = await asyncio.to_thread(
                instaloader.Profile.from_username,
                loader.context,
                username
            )

            if profile.is_private:
                await update.message.reply_text(
                    "🔒 الحساب خاص، لا يمكن عرض معلوماته بهذه الخدمة. لم تُخصم أي نقطة."
                )
                return

            def show(value):
                return str(value) if value is not None else "غير متاح"

            caption = (
                "📸 معلومات حساب إنستغرام\n\n"
                f"👤 الاسم: {show(profile.full_name)}\n"
                f"🆔 المعرّف: {show(profile.userid)}\n"
                f"📛 اسم المستخدم: @{profile.username}\n"
                f"👥 المتابعون: {show(profile.followers)}\n"
                f"➡️ المتابَعون: {show(profile.followees)}\n"
                f"🖼️ المنشورات: {show(profile.mediacount)}\n"
                f"🔗 الرابط: https://www.instagram.com/{profile.username}/"
            )

            try:
                await update.message.reply_photo(
                    photo=profile.profile_pic_url,
                    caption=caption
                )
            except Exception:
                await update.message.reply_text(
                    caption + "\n\n⚠️ تعذّر عرض صورة الحساب."
                )

        except Exception:
            await update.message.reply_text(
                "❌ تعذّر جلب معلومات الحساب حالياً. لم تُخصم أي نقطة. "
                "تأكد من اسم المستخدم وأن الحساب عام، ثم حاول لاحقاً."
            )
            return

        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()
            if not row or row[0] < 1:
                con.rollback()
                await update.message.reply_text(
                    "⚠️ عُرضت المعلومات، لكن الرصيد لم يعد كافياً لخصم النقطة."
                )
                return

            con.execute(
                "UPDATE users SET points=points-1 WHERE user_id=?", (uid,)
            )
            con.execute(
                """INSERT INTO points_history
                (user_id, admin_id, amount, transaction_type, reason, created_at)
                VALUES (?, NULL, -1, 'service', ?, ?)""",
                (uid, "معلومات إنستغرام", datetime.now(timezone.utc).isoformat())
            )
            con.commit()
        except Exception:
            con.rollback()
            await update.message.reply_text(
                "⚠️ عُرضت المعلومات، لكن تعذّر تسجيل خصم النقطة. أبلغ المدير."
            )
        finally:
            con.close()
        return

    if context.user_data.get("awaiting_tiktok"):
        import json
        import re
        import requests

        value = (update.message.text or "").strip()

        if "://" in value:
            parsed = urlparse(value)
            if parsed.hostname not in ("tiktok.com", "www.tiktok.com", "m.tiktok.com"):
                await update.message.reply_text("❌ أرسل رابط تيك توك صحيحاً أو اسم المستخدم.")
                return
            username = parsed.path.strip("/").removeprefix("@").split("/")[0]
        else:
            username = value.lstrip("@").strip("/")

        if (not username or len(username) > 30 or
                not all(c.isalnum() or c in "._" for c in username)):
            await update.message.reply_text("❌ اسم المستخدم أو الرابط غير صالح.")
            return

        context.user_data.pop("awaiting_tiktok", None)

        con = db()
        try:
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()
        finally:
            con.close()

        if not row or row[0] < 1:
            await update.message.reply_text("❌ تحتاج إلى نقطة واحدة لاستخدام هذه الخدمة.")
            return

        await update.message.reply_text("🔎 جارٍ جلب المعلومات العامة لحساب تيك توك...")

        def fetch_profile():
            url = f"https://www.tiktok.com/@{username}"
            response = requests.get(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=20
            )
            response.raise_for_status()

            match = re.search(
                r'<script[^>]*id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
                response.text,
                re.S
            )
            if not match:
                raise ValueError("لم يعثر على بيانات الحساب العامة.")

            data = json.loads(match.group(1))
            user = data.get("__DEFAULT_SCOPE__", {}).get(
                "webapp.user-detail", {}
            ).get("userInfo", {})

            profile = user.get("user", {})
            stats = user.get("stats", {})
            if not profile:
                raise ValueError("بيانات الحساب غير مكتملة.")

            return profile, stats

        try:
            profile, stats = await asyncio.to_thread(fetch_profile)

            def show(value):
                return str(value) if value is not None else "غير متاح"

            account_name = profile.get("uniqueId") or username
            caption = (
                "🎵 معلومات حساب تيك توك\n\n"
                f"👤 الاسم: {show(profile.get('nickname'))}\n"
                f"📛 اسم المستخدم: @{account_name}\n"
                f"🆔 المعرّف: {show(profile.get('id'))}\n"
                f"👥 المتابعون: {show(stats.get('followerCount'))}\n"
                f"➡️ المتابَعون: {show(stats.get('followingCount'))}\n"
                f"🎬 الفيديوهات: {show(stats.get('videoCount'))}\n"
                f"🔗 الرابط: https://www.tiktok.com/@{account_name}"
            )

            avatar = profile.get("avatarLarger")
            if avatar:
                try:
                    await update.message.reply_photo(
                        photo=avatar,
                        caption=caption
                    )
                except Exception:
                    await update.message.reply_text(
                        caption + "\n\n⚠️ تعذّر عرض صورة الحساب."
                    )
            else:
                await update.message.reply_text(caption)

        except Exception:
            await update.message.reply_text(
                "❌ تعذّر جلب أو إرسال معلومات الحساب حالياً. لم تُخصم أي نقطة. "
                "قد يكون تيك توك حجب الطلب أو أن الحساب غير متاح. حاول لاحقاً."
            )
            return

        con = db()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT points FROM users WHERE user_id=?", (uid,)
            ).fetchone()

            if not row or row[0] < 1:
                con.rollback()
                await update.message.reply_text(
                    "⚠️ عُرضت المعلومات، لكن الرصيد لم يعد كافياً لخصم النقطة."
                )
                return

            con.execute(
                "UPDATE users SET points=points-1 WHERE user_id=?", (uid,)
            )
            con.execute(
                """INSERT INTO points_history
                (user_id, admin_id, amount, transaction_type, reason, created_at)
                VALUES (?, NULL, -1, 'service', ?, ?)""",
                (uid, "معلومات تيك توك", datetime.now(timezone.utc).isoformat())
            )
            con.commit()
        except Exception:
            con.rollback()
            await update.message.reply_text(
                "⚠️ عُرضت المعلومات، لكن تعذّر تسجيل خصم النقطة. أبلغ المدير."
            )
        finally:
            con.close()
        return

    if uid == ADMIN_ID and context.user_data.get("awaiting_task"):
        desc = update.message.text.strip()
        if desc:
            con = db()
            con.execute("INSERT INTO tasks(description) VALUES(?)", (desc,))
            con.commit()
            con.close()
            context.user_data["awaiting_task"] = False
            await update.message.reply_text(t(uid, "task_added"))
        return

async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text(t(uid, "not_admin"))
        return
    try:
        _, user_id, task_id = update.message.text.split("_")
        user_id, task_id = int(user_id), int(task_id)
    except Exception:
        return
    con = db()
    cur = con.execute("UPDATE submissions SET status='approved' WHERE user_id=? AND task_id=? AND status='pending'",
                      (user_id, task_id))
    if cur.rowcount:
        con.execute("UPDATE users SET points=points+1 WHERE user_id=?", (user_id,))
        con.commit()
        await context.bot.send_message(user_id, "✅ تمت الموافقة على مهمتك! أُضيفت نقطة واحدة.")
        await update.message.reply_text(t(uid, "approved"))
    else:
        await update.message.reply_text("الطلب غير موجود أو تمت مراجعته.")
    con.close()

async def reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid != ADMIN_ID:
        await update.message.reply_text(t(uid, "not_admin"))
        return
    try:
        _, user_id, task_id = update.message.text.split("_")
        user_id, task_id = int(user_id), int(task_id)
    except Exception:
        return
    con = db()
    cur = con.execute("UPDATE submissions SET status='rejected' WHERE user_id=? AND task_id=? AND status='pending'",
                      (user_id, task_id))
    con.commit()
    con.close()
    if cur.rowcount:
        await context.bot.send_message(user_id, "❌ لم تتم الموافقة على المهمة.")
    await update.message.reply_text(t(uid, "rejected") if cur.rowcount else "الطلب غير موجود أو تمت مراجعته.")

def main():
    if not BOT_TOKEN:
        raise SystemExit("Set BOT_TOKEN as an environment variable before starting the bot.")
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(CallbackQueryHandler(callbacks))
    app.add_handler(MessageHandler(filters.PHOTO, qr_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_messages))
    app.add_handler(MessageHandler(filters.Regex(r"^/approve_\d+_\d+$"), approve))
    app.add_handler(MessageHandler(filters.Regex(r"^/reject_\d+_\d+$"), reject))
    print("MOHZONE POINTS is running.")
    app.run_polling()

if __name__ == "__main__":
    main()
