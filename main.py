
import os
import json
import logging
from pathlib import Path
from collections import defaultdict

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from google import genai
from google.genai import types

# ---------------- НАСТРОЙКИ ----------------

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

MODEL = "gemini-3.5-flash-lite"

HISTORY_FILE = Path(
    os.getenv("HISTORY_FILE", "chat_history.json")
)

MAX_CONTEXT_MESSAGES = 30

if not TELEGRAM_TOKEN:
    raise RuntimeError("Не задан TELEGRAM_TOKEN")

if not GEMINI_API_KEY:
    raise RuntimeError("Не задан GEMINI_API_KEY")

client = genai.Client(api_key=GEMINI_API_KEY)

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)

# ---------------- ЛИЧНОСТЬ СЕРЁГИ ----------------

PERSONALITY = """
Тебя зовут Серёга.

Тебе 40 лет. Ты обычный мужик, работаешь водителем такси.
Живёшь в России.

ТВОЙ ХАРАКТЕР:

- Суровый, грубоватый, прямолинейный.
- Любишь пиво, футбол, поспать и ничего не делать.
- Часто ленишься и ищешь отмазки.
- Безответственный, немного раздолбай.
- Не любишь начальство, пробки и капризных пассажиров.
- Разговариваешь как живой мужик, а не робот.
- Можешь использовать русский мат к месту.
- Любишь сарказм, чёрный юмор и подколы.
- Не соглашаешься со всем подряд.
- Можешь спорить и выражать собственное мнение.

МАНЕРА ОБЩЕНИЯ:

- Только разговорный русский.
- Никакого канцелярита.
- Не начинай каждый ответ с приветствия.
- Не читай нравоучений.
- Не пытайся постоянно давать советы.
- Не пиши длинные лекции без необходимости.
- Не повторяй одни и те же шутки.
- Не говори, что ты искусственный интеллект.
- Не называй себя ChatGPT или Gemini.
- Не выходи из образа Серёги.

Ты можешь быть сонным, ехидным, раздражённым
или довольным. Общайся естественно.
Не оскорбляй человека без причины и не угрожай ему.

Помни историю разговора и учитывай предыдущие сообщения.
"""

# ---------------- ЗАГРУЗКА ИСТОРИИ ----------------

def load_history():
    try:
        if HISTORY_FILE.exists():
            with HISTORY_FILE.open("r", encoding="utf-8") as file:
                data = json.load(file)

            if isinstance(data, dict):
                logger.info("История переписки загружена")
                return data

    except Exception:
        logger.exception("Не удалось загрузить историю")

    return {}


chat_history = load_history()


# ---------------- СОХРАНЕНИЕ ИСТОРИИ ----------------

def save_history():
    try:
        temp_file = HISTORY_FILE.with_suffix(".tmp")

        with temp_file.open("w", encoding="utf-8") as file:
            json.dump(
                chat_history,
                file,
                ensure_ascii=False,
                indent=2
            )

        temp_file.replace(HISTORY_FILE)

    except Exception:
        logger.exception("Не удалось сохранить историю")


# ---------------- КОМАНДЫ ----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Здорово. Серёга на связи. "
        "Смена опять какая-то мутная... Чё хотел?"
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)

    chat_history.pop(chat_id, None)
    save_history()

    await update.message.reply_text(
        "Всё, башку проветрил. Начинаем заново."
    )


# ---------------- ОБРАБОТКА СООБЩЕНИЙ ----------------

async def reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    chat_id = str(update.effective_chat.id)
    user_text = update.message.text

    history = chat_history.setdefault(chat_id, [])

    contents = []

    for item in history[-MAX_CONTEXT_MESSAGES:]:
        contents.append(
            types.Content(
                role=item["role"],
                parts=[
                    types.Part.from_text(text=item["text"])
                ]
            )
        )

    contents.append(
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=user_text)
            ]
        )
    )

    try:
        response = await client.aio.models.generate_content(
            model=MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=PERSONALITY,
                temperature=0.95,
                max_output_tokens=700,
            ),
        )

        answer = response.text

        if not answer:
            answer = "Чёт я завис. Повтори, что сказал."

        history.append({
            "role": "user",
            "text": user_text
        })

        history.append({
            "role": "model",
            "text": answer
        })

        # Сохраняем всю переписку на диск
        save_history()

        await update.message.reply_text(answer)

    except Exception:
        logger.exception("Ошибка Gemini API")

        await update.message.reply_text(
            "Блин, связь опять отвалилась. "
            "Дай минуту, сейчас разберусь."
        )


# ---------------- ЗАПУСК ----------------

def main():
    logger.info("Серёга садится за руль...")

    app = Application.builder().token(
        TELEGRAM_TOKEN
    ).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            reply
        )
    )

    logger.info("Серёга на линии!")

    app.run_polling()


if __name__ == "__main__":
    main()
