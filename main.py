
import logging
import config
import database as db

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

logging.basicConfig(level=logging.INFO)

def admin(uid):
    return uid in config.ADMIN_IDS


def user_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📝 ثبت‌نام", callback_data="register")],
        [InlineKeyboardButton("👤 اطلاعات من", callback_data="myinfo")],
        [InlineKeyboardButton("🏆 مشاهده برندگان", callback_data="winners")]
    ])


def admin_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👥 شرکت‌کنندگان", callback_data="users")],
        [InlineKeyboardButton("📊 آمار", callback_data="stats")],
        [InlineKeyboardButton("🏆 انتخاب دو برنده", callback_data="choose")],
        [InlineKeyboardButton("📢 اعلام برندگان", callback_data="announce")],
        [InlineKeyboardButton("🔒 باز / بسته کردن ثبت‌نام", callback_data="toggle")]
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if admin(update.effective_user.id):
        await update.message.reply_text(
            "👑 پنل مدیریت",
            reply_markup=admin_keyboard()
        )
    else:
        await update.message.reply_text(
            "به ربات ثبت‌نام خوش آمدید.",
            reply_markup=user_keyboard()
        )


async def callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    uid = q.from_user.id
    data = q.data

    if data == "register":
        if not db.registration_open():
            await q.message.reply_text("ثبت‌نام بسته است.")
            return

        if db.get_user(uid):
            await q.message.reply_text("شما قبلاً ثبت‌نام کرده‌اید.")
            return

        context.user_data["waiting_name"] = True
        await q.message.reply_text("نام و نام خانوادگی خود را وارد کنید:")

    elif data == "myinfo":
        user = db.get_user(uid)
        await q.message.reply_text(
            f"نام شما: {user[1]}" if user else "شما ثبت‌نام نکرده‌اید."
        )

    elif data == "winners":
        winners = db.get_winners()
        if len(winners) != 2:
            await q.message.reply_text("هنوز برندگان اعلام نشده‌اند.")
        else:
            await q.message.reply_text(
                "🏆 برندگان:\n\n" +
                "\n".join(f"{w[0]}. {w[2]}" for w in winners)
            )

    elif not admin(uid):
        return

    elif data == "stats":
        await q.message.reply_text(
            f"تعداد شرکت‌کنندگان: {db.count_users()}\n"
            f"ثبت‌نام: {'باز' if db.registration_open() else 'بسته'}"
        )

    elif data == "users":
        users = db.get_users()
        if not users:
            await q.message.reply_text("شرکت‌کننده‌ای وجود ندارد.")
            return

        for i in range(0, len(users), 20):
            part = users[i:i+20]
            msg = "\n".join(
                f"{i+j+1}. {u[1]} | ID: {u[0]}"
                for j, u in enumerate(part)
            )
            await q.message.reply_text(msg)

    elif data == "toggle":
        status = db.toggle_registration()
        await q.message.reply_text(
            "ثبت‌نام باز شد." if status else "ثبت‌نام بسته شد."
        )

    elif data == "choose":
        users = db.get_users()
        if len(users) < 2:
            await q.message.reply_text("حداقل دو نفر لازم است.")
            return

        context.user_data["selected"] = []

        keyboard = [
            [InlineKeyboardButton(
                u[1][:50],
                callback_data=f"pick:{u[0]}"
            )]
            for u in users
        ]

        await q.message.reply_text(
            "نفر اول را انتخاب کن:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    elif data.startswith("pick:"):
        selected = context.user_data.get("selected", [])
        winner_id = int(data.split(":")[1])

        if winner_id in selected:
            await q.message.reply_text("این فرد قبلاً انتخاب شده.")
            return

        if not db.get_user(winner_id):
            await q.message.reply_text("شرکت‌کننده معتبر نیست.")
            return

        selected.append(winner_id)
        context.user_data["selected"] = selected

        if len(selected) == 1:
            users = db.get_users()
            keyboard = [
                [InlineKeyboardButton(
                    u[1][:50],
                    callback_data=f"pick:{u[0]}"
                )]
                for u in users if u[0] != selected[0]
            ]

            await q.message.reply_text(
                "نفر اول انتخاب شد. نفر دوم را انتخاب کن:",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )

        else:
            db.save_winners(selected[0], selected[1])
            context.user_data.pop("selected", None)

            await q.message.reply_text(
                "هر دو برنده با موفقیت انتخاب شدند."
            )

    elif data == "announce":
        winners = db.get_winners()

        if len(winners) != 2:
            await q.message.reply_text("ابتدا دو برنده انتخاب کن.")
            return

        message = (
            "🏆 برندگان مسابقه:\n\n"
            f"🥇 {winners[0][2]}\n"
            f"🥈 {winners[1][2]}"
        )

        await q.message.reply_text(message)

        for w in winners:
            try:
                await context.bot.send_message(
                    chat_id=w[1],
                    text=f"🎉 تبریک! شما برنده مسابقه هستید.\nنام: {w[2]}"
                )
            except Exception:
                logging.exception("Winner notification failed")


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id

    if not context.user_data.get("waiting_name"):
        return

    if not db.registration_open():
        context.user_data.pop("waiting_name", None)
        await update.message.reply_text("ثبت‌نام بسته شده است.")
        return

    name = update.message.text.strip()

    if len(name) < 3 or len(name) > 80 or len(name.split()) < 2:
        await update.message.reply_text(
            "لطفاً نام و نام خانوادگی معتبر وارد کنید."
        )
        return

    if db.get_user(uid):
        context.user_data.pop("waiting_name", None)
        await update.message.reply_text("شما قبلاً ثبت‌نام کرده‌اید.")
        return

    db.register(uid, name, update.effective_user.username)
    context.user_data.pop("waiting_name", None)

    await update.message.reply_text(
        f"✅ ثبت‌نام انجام شد.\nنام: {name}",
        reply_markup=user_keyboard()
    )


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if admin(update.effective_user.id):
        await update.message.reply_text(
            "پنل مدیریت:",
            reply_markup=admin_keyboard()
        )


def main():
    db.init_db()

    app = Application.builder().token(config.BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CallbackQueryHandler(callbacks))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        text_handler
    ))

    print("Lottery Bot Started")
    app.run_polling()


if __name__ == "__main__":
    main()
