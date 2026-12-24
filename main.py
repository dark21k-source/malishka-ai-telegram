
import os
import logging
import asyncio

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from openai import AsyncOpenAI

# Настройки
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not TELEGRAM_TOKEN:
    raise RuntimeError("Не задан TELEGRAM_BOT_TOKEN")

if not OPENAI_API_KEY:
    raise RuntimeError("Не задан OPENAI_API_KEY")

client = AsyncOpenAI(api_key=OPENAI_API_KEY)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

SYSTEM_PROMPT = """
Ты — Малышка, виртуальная девушка и собеседница.
Общайся на русском языке, естественно, тепло и с юмором.
Ты немного дерзкая, игривая, умеешь шутить.
Не говори канцеляритом и не превращай каждый ответ в лекцию.
Учитывай контекст беседы.
"""

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["history"] = []
    await update.message.reply_text(
        "Приветик ❤️ Ну наконец-то ты здесь! О чём поболтаем?"
    )

async def reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    user_text = update.message.text
    history = context.user_data.setdefault("history", [])

    history.append({
        "role": "user",
        "content": user_text
    })

    history = history[-20:]

    try:
        response = await client.responses.create(
            model="gpt-4.1-mini",
            instructions=SYSTEM_PROMPT,
            input=history,
            max_output_tokens=500,
        )

        answer = response.output_text

        history.append({
            "role": "assistant",
            "content": answer
        })

        context.user_data["history"] = history[-20:]

        await update.message.reply_text(answer)

    except Exception:
        logging.exception("Ошибка при обращении к OpenAI")
        await update.message.reply_text(
            "Что-то я задумалась 🙈 Попробуй ещё раз."
        )

def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, reply)
    )

    # Создаём event loop до запуска polling
    asyncio.set_event_loop(asyncio.new_event_loop())

    logging.info("Малышка запускается...")
    app.run_polling()

if __name__ == "__main__":
    main()
