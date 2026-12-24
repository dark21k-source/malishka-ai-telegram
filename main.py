
import os
import logging
from aiohttp import web
from telegram import Update
from telegram.ext import (
    Application,
    MessageHandler,
    ContextTypes,
    filters,
)
from openai import AsyncOpenAI

logging.basicConfig(level=logging.INFO)

TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
OPENAI_KEY = os.environ["OPENAI_API_KEY"]
RENDER_URL = os.environ["RENDER_EXTERNAL_URL"].rstrip("/")
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]

client = AsyncOpenAI(api_key=OPENAI_KEY)

SYSTEM_PROMPT = """
Ты — Малышка, виртуальная девушка и собеседница.
Общайся на русском языке, естественно, тепло и с юмором.
Ты немного дерзкая, игривая, умеешь шутить и поддерживать разговор.
Не говори канцеляритом и не превращай каждый ответ в лекцию.
Учитывай контекст беседы и отвечай живо.
"""

bot_app = Application.builder().token(TELEGRAM_TOKEN).build()


async def reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    history = context.user_data.get("history", [])
    history.append({
        "role": "user",
        "content": update.message.text
    })

    try:
        response = await client.responses.create(
            model="gpt-4.1-mini",
            instructions=SYSTEM_PROMPT,
            input=history[-20:],
            max_output_tokens=500
        )

        answer = response.output_text
        await update.message.reply_text(answer)

        history.append({
            "role": "assistant",
            "content": answer
        })
        context.user_data["history"] = history[-20:]

    except Exception:
        logging.exception("Ошибка OpenAI")
        await update.message.reply_text(
            "Что-то я задумалась 🙈 Попробуй ещё раз."
        )


bot_app.add_handler(
    MessageHandler(filters.TEXT & ~filters.COMMAND, reply)
)


async def health(request):
    return web.Response(text="Malishka is alive!")


async def telegram_webhook(request):
    if request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token"
    ) != WEBHOOK_SECRET:
        raise web.HTTPUnauthorized()

    data = await request.json()
    update = Update.de_json(data, bot_app.bot)
    await bot_app.process_update(update)

    return web.Response(text="OK")


async def on_startup(app):
    await bot_app.initialize()
    await bot_app.start()

    await bot_app.bot.set_webhook(
        url=f"{RENDER_URL}/webhook",
        secret_token=WEBHOOK_SECRET
    )


async def on_cleanup(app):
    await bot_app.bot.delete_webhook()
    await bot_app.stop()
    await bot_app.shutdown()


server = web.Application()
server.router.add_get("/", health)
server.router.add_post("/webhook", telegram_webhook)
server.on_startup.append(on_startup)
server.on_cleanup.append(on_cleanup)


if __name__ == "__main__":
    web.run_app(
        server,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
    )
