import os
import logging
from telegram import Update
from telegram.ext import Application, MessageHandler, ContextTypes, filters
from openai import OpenAI

logging.basicConfig(level=logging.INFO)

client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

SYSTEM_PROMPT = """
Ты — Малышка, виртуальная девушка и собеседница.
Общайся на русском языке, естественно, тепло и с юмором.
Ты немного дерзкая, игривая, умеешь шутить и поддерживать разговор.
Не говори канцеляритом и не превращай каждый ответ в лекцию.
Помни контекст текущего разговора.
"""

async def reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_message = update.message.text
    history = context.user_data.get("history", [])

    history.append({"role": "user", "content": user_message})

    try:
        response = client.responses.create(
            model="gpt-4.1-mini",
            instructions=SYSTEM_PROMPT,
            input=history[-20:]
        )

        answer = response.output_text
        await update.message.reply_text(answer)

        history.append({"role": "assistant", "content": answer})
        context.user_data["history"] = history[-20:]

    except Exception:
        logging.exception("Ошибка ответа")
        await update.message.reply_text("Что-то я задумалась 🙈 Попробуй ещё раз.")

def main():
    app = Application.builder().token(
        os.environ["TELEGRAM_BOT_TOKEN"]
    ).build()

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply))
    app.run_polling()

if __name__ == "__main__":
    main()
