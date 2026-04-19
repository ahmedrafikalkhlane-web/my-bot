import logging
import sqlite3
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, Bot
from telegram.ext import Updater, CommandHandler, MessageHandler, CallbackQueryHandler, Filters, CallbackContext
import time
import threading

# 🔧 الإعدادات الأساسية - غير هذه القيم فقط
BOT_TOKEN = "8486520169:AAHqmc7ZuYiz3XEUJRSV3tzEN0tN7kIJo2E"
GROUP_ID = "@aseec1"  # جروب الزبائن
PUBLISH_CHANNEL_ID = "@AGaghjksbshs"  # قناة التفعيلات
ADMIN_USER_ID = 6158346120  # معرف الأدمن الرقمي
ADMIN_CONTACT = "@IY_L1"  # يوزر الأدمن

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# قاعدة بيانات
conn = sqlite3.connect('subscriptions.db', check_same_thread=False)
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS subscribers
             (user_id INTEGER PRIMARY KEY,
              username TEXT,
              first_name TEXT,
              subscribe_date TEXT,
              expire_date TEXT,
              is_active INTEGER DEFAULT 1)''')
conn.commit()

def add_subscriber(user_id, username, first_name):
    now = datetime.now()
    expire = now + timedelta(days=30)
    c.execute("INSERT OR REPLACE INTO subscribers (user_id, username, first_name, subscribe_date, expire_date, is_active) VALUES (?, ?, ?, ?, ?, 1)",
              (user_id, username, first_name, now.strftime("%Y-%m-%d %H:%M:%S"), expire.strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    return now, expire

def remove_subscriber(user_id):
    c.execute("UPDATE subscribers SET is_active = 0 WHERE user_id = ?", (user_id,))
    conn.commit()

def is_subscribed(user_id):
    c.execute("SELECT is_active, expire_date FROM subscribers WHERE user_id = ?", (user_id,))
    result = c.fetchone()
    if result and result[0] == 1:
        expire_date = datetime.strptime(result[1], "%Y-%m-%d %H:%M:%S")
        return expire_date > datetime.now()
    return False

def get_active_subscribers():
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("SELECT user_id, username, first_name, expire_date FROM subscribers WHERE is_active = 1 AND expire_date > ?", (now,))
    return c.fetchall()

def get_expire_date(user_id):
    c.execute("SELECT expire_date FROM subscribers WHERE user_id = ? AND is_active = 1", (user_id,))
    result = c.fetchone()
    return result[0] if result else None

def get_subscribers_count():
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("SELECT COUNT(*) FROM subscribers WHERE is_active = 1 AND expire_date > ?", (now,))
    return c.fetchone()[0]

# 🎨 الأزرار (بدون زخرفة)
def get_subscribe_button():
    keyboard = [[InlineKeyboardButton("✨ اشترك الان واحصل على مشوار ✨", url=f"https://t.me/{ADMIN_CONTACT.replace('@','')}")]]
    return InlineKeyboardMarkup(keyboard)

def get_contact_admin_button():
    keyboard = [[InlineKeyboardButton("📞 تواصل مع الادمن 📞", url=f"https://t.me/{ADMIN_CONTACT.replace('@','')}")]]
    return InlineKeyboardMarkup(keyboard)

def get_open_private_button(user_id):
    user_link = f"tg://user?id={user_id}"
    keyboard = [[InlineKeyboardButton("💬 فتح الخاص مع العميل 💬", url=user_link)]]
    return InlineKeyboardMarkup(keyboard)

def get_admin_panel():
    keyboard = [
        [InlineKeyboardButton("✅ تفعيل اشتراك عميل ✅", callback_data="admin_activate")],
        [InlineKeyboardButton("❌ الغاء اشتراك عميل ❌", callback_data="admin_deactivate")],
        [InlineKeyboardButton("📊 عدد المشتركين 📊", callback_data="admin_count")],
        [InlineKeyboardButton("📋 عرض المشتركين 📋", callback_data="admin_list")],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_main_menu(user_id):
    if is_subscribed(user_id):
        expire_date = get_expire_date(user_id)
        keyboard = [[InlineKeyboardButton("✅ اشتراك فعال ✅", callback_data="no")]]
        return InlineKeyboardMarkup(keyboard), f"✅ انت مشترك بالفعل!\n📅 ينتهي في: {expire_date[:10]}"
    else:
        keyboard = [[InlineKeyboardButton("✨ اضغط للاشتراك والتواصل مع الادمن ✨", url=f"https://t.me/{ADMIN_CONTACT.replace('@','')}")]]
        return InlineKeyboardMarkup(keyboard), "⚠️ انت غير مشترك\n✨ اضغط على الزر للتواصل مع الادمن والاشتراك ✨"

# 🤖 أوامر البوت
def start(update: Update, context: CallbackContext):
    user = update.effective_user
    button, status = get_main_menu(user.id)
    msg = f"""🌟 مرحباً بك {user.first_name} في بوت المشاوير 🌟

━━━━━━━━━━━━━━━━━━━━━
🆔 الايدي الخاص بك: `{user.id}`
━━━━━━━━━━━━━━━━━━━━━

{status}

📅 مدة الاشتراك: شهر واحد
"""
    update.message.reply_text(msg, reply_markup=button, parse_mode="Markdown")

def handle_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    query.answer()
    user = query.from_user
    
    if query.data == "admin_activate" and user.id == ADMIN_USER_ID:
        query.edit_message_text("📝 ارسل: `/activate_user [الايدي]`", parse_mode="Markdown")
    elif query.data == "admin_deactivate" and user.id == ADMIN_USER_ID:
        query.edit_message_text("📝 ارسل: `/deactivate_user [الايدي]`", parse_mode="Markdown")
    elif query.data == "admin_count" and user.id == ADMIN_USER_ID:
        count = get_subscribers_count()
        query.edit_message_text(f"📊 عدد المشتركين: {count}")
    elif query.data == "admin_list" and user.id == ADMIN_USER_ID:
        subs = get_active_subscribers()
        if subs:
            msg = "📋 المشتركون النشطون:\n\n"
            for s in subs:
                msg += f"👤 {s[2]}\n🆔 `{s[0]}`\n📅 ينتهي: {s[3][:10]}\n━━━━━━━━━━━━━━━\n"
            query.edit_message_text(msg, parse_mode="Markdown")
        else:
            query.edit_message_text("📭 لا يوجد مشتركون")

def activate_user(update: Update, context: CallbackContext):
    if update.effective_user.id != ADMIN_USER_ID:
        return
    try:
        user_id = int(context.args[0])
        try:
            chat = context.bot.get_chat(user_id)
            username = chat.username or "لا يوجد"
            first_name = chat.first_name or "مستخدم"
        except:
            username = "غير معروف"
            first_name = "مستخدم"
        
        start_date, end_date = add_subscriber(user_id, username, first_name)
        update.message.reply_text(f"✅ تم تفعيل {first_name}\n📅 حتى {end_date.strftime('%Y-%m-%d')}")
        
        try:
            context.bot.send_message(
                user_id,
                f"🎉 تهانينا! تم تفعيل اشتراكك! 🎉\n\n━━━━━━━━━━━━━━━━━━━━━\n📅 من: {start_date.strftime('%Y-%m-%d')}\n📅 إلى: {end_date.strftime('%Y-%m-%d')}\n━━━━━━━━━━━━━━━━━━━━━\n\n✅ ستصلك جميع طلبات العملاء\n💬 كل رسالة مع زر فتح الخاص",
                reply_markup=get_contact_admin_button()
            )
        except:
            pass
    except:
        update.message.reply_text("⚠️ استخدم: `/activate_user [الايدي]`", parse_mode="Markdown")

def deactivate_user(update: Update, context: CallbackContext):
    if update.effective_user.id != ADMIN_USER_ID:
        return
    try:
        user_id = int(context.args[0])
        remove_subscriber(user_id)
        update.message.reply_text(f"✅ تم الغاء اشتراك {user_id}")
        try:
            context.bot.send_message(user_id, "⚠️ تم الغاء اشتراكك\n📞 تواصل مع الادمن للتجديد", reply_markup=get_contact_admin_button())
        except:
            pass
    except:
        update.message.reply_text("⚠️ استخدم: `/deactivate_user [الايدي]`", parse_mode="Markdown")

def admin_panel(update: Update, context: CallbackContext):
    if update.effective_user.id != ADMIN_USER_ID:
        update.message.reply_text("⛔ غير مصرح لك")
        return
    update.message.reply_text("🔧 لوحة تحكم الادمن", reply_markup=get_admin_panel(), parse_mode="Markdown")

# 📝 معالجة رسائل الجروب (بدون زخرفة، فقط رموز تعبيرية)
def handle_group_messages(update: Update, context: CallbackContext):
    message = update.effective_message
    
    if not message or not message.text:
        return
    if message.from_user.is_bot:
        return
    if message.chat.type not in ["group", "supergroup"]:
        return
    
    print(f"✅ استلمت رسالة من الجروب: {message.text}")
    
    # 📝 تنسيق الرسالة برموز تعبيرية فقط (بدون زخرفة)
    formatted_message = f"""

{message.text}
"""
    
    # 1️⃣ إرسال الرسالة إلى قناة التفعيلات مع زر اشترك
    try:
        context.bot.send_message(
            chat_id=PUBLISH_CHANNEL_ID,
            text=formatted_message,
            reply_markup=get_subscribe_button()
        )
        print("✅ تم الإرسال إلى قناة التفعيلات")
    except Exception as e:
        print(f"❌ خطأ في الإرسال للقناة: {e}")
    
    # 2️⃣ إرسال الرسالة للمشتركين النشطين فقط مع زر فتح الخاص
    active_subs = get_active_subscribers()
    print(f"عدد المشتركين النشطين: {len(active_subs)}")
    
    for sub in active_subs:
        user_id = sub[0]
        try:
            context.bot.send_message(
                chat_id=user_id,
                text=formatted_message,
                reply_markup=get_open_private_button(message.from_user.id)
            )
            print(f"✅ تم الإرسال للمشترك {user_id}")
        except Exception as e:
            print(f"❌ فشل الإرسال لـ {user_id}: {e}")

# ⏰ فحص الاشتراكات المنتهية
def check_expiring():
    while True:
        try:
            now = datetime.now()
            c.execute("SELECT user_id, first_name, expire_date FROM subscribers WHERE is_active = 1")
            users = c.fetchall()
            for user_id, first_name, expire_date in users:
                expire_dt = datetime.strptime(expire_date, "%Y-%m-%d %H:%M:%S")
                days_left = (expire_dt - now).days
                
                if 0 <= days_left <= 2:
                    bot = Bot(token=BOT_TOKEN)
                    bot.send_message(
                        user_id,
                        f"""⚠️ تنبيه هام ⚠️

👤 عزيزي {first_name}

⌛ اشتراكك على وشك الانتهاء!
📅 ينتهي في: {expire_dt.strftime('%Y-%m-%d')}
🗓️ المتبقي: {days_left} يوم

🔔 يرجى تجديد اشتراكك""",
                        reply_markup=get_contact_admin_button()
                    )
                
                elif days_left < 0:
                    remove_subscriber(user_id)
                    bot = Bot(token=BOT_TOKEN)
                    bot.send_message(
                        user_id,
                        f"""❌ انتهى اشتراكك ❌

👤 عزيزي {first_name}

⌛ لقد انتهت صلاحية اشتراكك

🔔 لن تصلك أي رسائل جديدة

📞 تواصل مع الادمن للتجديد""",
                        reply_markup=get_contact_admin_button()
                    )
        except Exception as e:
            print(f"خطأ في الفحص: {e}")
        time.sleep(3600)

# تشغيل الفحص
threading.Thread(target=check_expiring, daemon=True).start()

# 🚀 تشغيل البوت
def main():
    updater = Updater(BOT_TOKEN, use_context=True)
    dp = updater.dispatcher
    
    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CommandHandler("admin", admin_panel))
    dp.add_handler(CommandHandler("activate_user", activate_user))
    dp.add_handler(CommandHandler("deactivate_user", deactivate_user))
    dp.add_handler(CallbackQueryHandler(handle_callback))
    dp.add_handler(MessageHandler(Filters.text & Filters.group, handle_group_messages))
    
    print("=" * 50)
    print("✅ البوت يعمل بنجاح!")
    print(f"📢 جروب الزبائن: {GROUP_ID}")
    print(f"📢 قناة التفعيلات: {PUBLISH_CHANNEL_ID}")
    print(f"👨‍💻 يوزر الأدمن: {ADMIN_CONTACT}")
    print("=" * 50)
    
    updater.start_polling()
    updater.idle()

if __name__ == "__main__":
    main()