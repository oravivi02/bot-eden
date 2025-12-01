import logging
import json
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
    ConversationHandler,
)

# ---------------------------------------------------------
# 👇👇👇 שים לב! עליך למלא את הפרטים כאן בקפידה 👇👇👇
# ---------------------------------------------------------
TOKEN = '7951063263:AAEdUNekMIKcEtoJ9SVuqH6AjqGRzamvCYI'  # דוגמה: '123456789:ABCdefGHIjklMNOpqrsTUVwxyz'
ADMIN_ID = 6848224952            # המספר האישי שלך (ID)
# ---------------------------------------------------------

GROUPS_FILE = 'groups.json'

# מצבים לשיחה
CHOOSING, WAITING_CONTENT, WAITING_GROUP_INPUT = range(3)

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)

# --- ניהול קבוצות ---
def load_groups():
    if not os.path.exists(GROUPS_FILE):
        return set()
    try:
        with open(GROUPS_FILE, 'r') as f:
            return set(json.load(f))
    except (json.JSONDecodeError, ValueError):
        return set()

def save_group_id(chat_id):
    groups = load_groups()
    if chat_id not in groups:
        groups.add(chat_id)
        with open(GROUPS_FILE, 'w') as f:
            json.dump(list(groups), f)
        return True
    return False

# --- התחלה ---
async def start_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # וידוא שהמשתמש הוא המנהל
    if update.effective_user.id != ADMIN_ID:
        return ConversationHandler.END

    keyboard = [
        [InlineKeyboardButton("🚀 מצב שידור מהיר", callback_data='new_post')],
        [InlineKeyboardButton("➕ הוסף קבוצה", callback_data='add_group_menu')],
        [InlineKeyboardButton("📋 סטטוס קבוצות", callback_data='count_groups')],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = "👋 **ברוך הבא למצב 'שיגור מהיר'!**\nכל מה שתשלח לי במצב שידור - יועבר מיד לקבוצות."
    
    if update.message:
        await update.message.reply_text(text, reply_markup=reply_markup)
    else:
        # מנסה לערוך, אם לא מצליח (כי ההודעה ישנה מדי) שולח חדשה
        try:
            await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
        except Exception:
            await update.callback_query.message.reply_text(text, reply_markup=reply_markup)
        
    return CHOOSING

# --- תפריט ראשי ---
async def menu_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    choice = query.data

    if choice == 'new_post':
        await query.edit_message_text(
            "⚡ **מצב שידור פעיל** ⚡\n\n"
            "שלח לי כעת תמונה (עם כיתוב) או הודעת טקסט.\n"
            "⚠️ **שים לב:** ההודעה תועבר **מיד** לכל הקבוצות ברגע שתשלח אותה.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 יציאה", callback_data='back_to_main')]])
        )
        return WAITING_CONTENT

    elif choice == 'add_group_menu':
        await query.edit_message_text(
            "➕ **הוספת קבוצה**\nהעבר לי הודעה מהקבוצה או שלח את ה-ID שלה.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 חזור", callback_data='back_to_main')]])
        )
        return WAITING_GROUP_INPUT

    elif choice == 'count_groups':
        count = len(load_groups())
        await query.edit_message_text(
            f"📊 הקבוצות המוגדרות: {count}",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 חזור", callback_data='back_to_main')]])
        )
        return CHOOSING

    elif choice == 'back_to_main':
        return await start_admin(update, context)

# --- פונקציית השיגור המיידי ---
async def instant_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    groups = load_groups()
    
    if not groups:
        await update.message.reply_text("⚠️ אין קבוצות ברשימה! הוסף קבוצות קודם.")
        return CHOOSING

    status_msg = await update.message.reply_text(f"🚀 משדר ל-{len(groups)} קבוצות...")
    
    success = 0
    fail = 0

    text = update.message.text
    photo = update.message.photo[-1].file_id if update.message.photo else None
    caption = update.message.caption

    for chat_id in groups:
        try:
            if photo:
                await context.bot.send_photo(chat_id=chat_id, photo=photo, caption=caption)
            elif text:
                await context.bot.send_message(chat_id=chat_id, text=text)
            success += 1
        except Exception:
            fail += 1

    await context.bot.edit_message_text(
        chat_id=update.effective_chat.id,
        message_id=status_msg.message_id,
        text=f"✅ **השידור הושלם!**\nנשלח בהצלחה: {success}\nנכשל: {fail}\n\nשלח הודעה נוספת לשידור או לחץ חזור.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 חזור לתפריט", callback_data='back_to_main')]])
    )
    
    return WAITING_CONTENT

# --- טיפול בהוספת קבוצות ---
async def handle_group_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = None
    title = "לא ידוע"

    if update.message.forward_from_chat:
        chat = update.message.forward_from_chat
        if chat.type in ['group', 'supergroup']:
            chat_id = chat.id
            title = chat.title
    elif update.message.text and update.message.text.lstrip('-').isdigit():
        chat_id = int(update.message.text)
        title = f"ID: {chat_id}"

    if chat_id:
        is_new = save_group_id(chat_id)
        msg = f"✅ הקבוצה **{title}** נוספה!" if is_new else "⚠️ הקבוצה כבר קיימת."
        await update.message.reply_text(msg, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 חזור", callback_data='back_to_main')]]))
        return CHOOSING
    else:
        await update.message.reply_text("❌ קלט לא תקין. העבר הודעה מקבוצה או שלח ID.")
        return WAITING_GROUP_INPUT

# --- אוטומציה ---
async def track_group_automatic(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type in ['group', 'supergroup']:
        save_group_id(update.effective_chat.id)

def main():
    # בדיקה שהמשתמש לא שכח למלא את הטוקן
    if TOKEN == 'כאן_תדביק_את_הטוקן_שלך' or not TOKEN:
        print("❌ שגיאה: לא הכנסת את הטוקן בקובץ הקוד!")
        return

    try:
        application = Application.builder().token(TOKEN).build()
    except Exception as e:
        print(f"❌ שגיאה בחיבור לטלגרם: {e}")
        print("אנא וודא שהעתקת את ה-Token המדויק מ-BotFather (ללא רווחים מיותרים).")
        return

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start_admin)],
        states={
            CHOOSING: [CallbackQueryHandler(menu_choice)],
            WAITING_CONTENT: [
                MessageHandler(filters.TEXT | filters.PHOTO, instant_broadcast),
                CallbackQueryHandler(menu_choice)
            ],
            WAITING_GROUP_INPUT: [
                MessageHandler(filters.TEXT | filters.FORWARDED, handle_group_input),
                CallbackQueryHandler(menu_choice)
            ]
        },
        fallbacks=[CommandHandler('cancel', start_admin)]
    )

    application.add_handler(conv_handler)
    application.add_handler(MessageHandler(filters.ChatType.GROUPS & (~filters.COMMAND), track_group_automatic))

    print("✅ הבוט מחובר ורץ בהצלחה!")
    application.run_polling()

if __name__ == '__main__':
    main()