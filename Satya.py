from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes
)

# Put your NEW BotFather token here
TOKEN = "8984513300:AAEwzns3HXsfHje915QMaek9sA-RnWkVTPM"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Hello! I am Satya, your AI Forward Checker.\n\n"
        "Forward me a suspicious message and I will analyze it."
    )


async def receive_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    message = update.message.text.strip()

    print("Received:", message)

    await update.message.reply_text(
        "🔎 SATYA ANALYSIS\n\n"
        f"📌 Claim:\n{message}\n\n"
        "⏳ Checking this claim..."
    )

# Create Telegram application
app = ApplicationBuilder().token(TOKEN).build()

# /start command
app.add_handler(
    CommandHandler("start", start)
)

# Normal text messages
app.add_handler(
    MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        receive_message
    )
)

print("🚀 Satya is running...")

# Start bot
app.run_polling()