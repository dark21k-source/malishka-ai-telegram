import os
import json
import logging
from pathlib import Path
from html import escape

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

BASE_DIR = Path(__file__).resolve().parent

HISTORY_FILE = Path(
    os.getenv("HISTORY_FILE", str(BASE_DIR / "chat_history.json"))
)

VOICE_DIR = BASE_DIR / "voice"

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

# ---------------- ГОЛОСОВЫЕ СЕРЁГИ ----------------

VOICE_FILES = {
    "arrival": "Ты там когда подъедешь.ogg",
    "advice": "Слушай больше.ogg",
    "warning": "Если поймёшь что пиздец, то звони пиши.ogg",
    "doubt": "Ох не пиздит бы ты а.ogg",
    "refusal": "Пиздуй в дрочильню.ogg",
    "annoyed": "Заткнись уже.ogg",
    "teasing": "Ах ты шулупень.ogg",
    "aggressive": "Я щас всех выебу в этом городе.ogg",
}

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
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)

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


# ---------------- ОТПРАВКА СООБЩЕНИЯ УЧАСТНИКУ ----------------

async def send_to_user(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    message = update.effective_message
    chat = update.effective_chat
    admin = update.effective_user

    if not message or not chat or not admin:
        return

    if chat.type not in ("group", "supergroup"):
        await message.reply_text(
            "Эта команда работает только в группе."
        )
        return

    # Проверяем, что команду отправил администратор этой группы.
    try:
        member = await context.bot.get_chat_member(
            chat_id=chat.id,
            user_id=admin.id
        )

        if member.status not in ("administrator", "creator"):
            await message.reply_text(
                "Команда доступна только администраторам группы."
            )
            return

    except Exception:
        logger.exception("Не удалось проверить права администратора")
        await message.reply_text(
            "Не удалось проверить права администратора. "
            "Проверь, что бот добавлен в группу."
        )
        return

    # Команда должна быть ответом на сообщение нужного участника.
    replied = message.reply_to_message

    if not replied or not replied.from_user:
        await message.reply_text(
            "Сначала ответь на сообщение нужного человека, "
            "затем отправь:\n"
            "/send текст сообщения"
        )
        return

    target = replied.from_user

    if target.is_bot:
        await message.reply_text(
            "Боту сообщение отправлять не будем."
        )
        return

    if not context.args:
        await message.reply_text(
            "После /send напиши текст сообщения."
        )
        return

    text_to_send = " ".join(context.args).strip()

    if not text_to_send:
        await message.reply_text(
            "Сообщение пустое. Добавь текст после /send."
        )
        return

    try:
        await context.bot.send_message(
            chat_id=chat.id,
            text=f"{target.mention_html()}, {escape(text_to_send)}",
            parse_mode="HTML",
            disable_web_page_preview=True,
        )

        await message.reply_text("Готово, сообщение отправлено.")

    except Exception:
        logger.exception("Ошибка отправки сообщения участнику")
        await message.reply_text(
            "Не получилось отправить сообщение. "
            "Подробности есть в логах бота."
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

    voice_options = "\n".join(
        f"- {key}: {filename}"
        for key, filename in VOICE_FILES.items()
    )

    selection_instruction = f"""
Ответь на последнее сообщение от лица Серёги.

У тебя есть готовые голосовые записи. Выбирай их только тогда,
когда фраза действительно подходит к ситуации и контексту.
Не подбирай голосовое просто по одному похожему слову.
Не отправляй грубую запись, если она неуместна.
Если ни одна запись не подходит, ответь обычным коротким текстом.

Доступные голосовые:
{voice_options}

Верни строго JSON такого вида:
{{
  "text": "Текстовый ответ или пустая строка",
  "voice": "ключ голосового или null"
}}

Правила:
1. Если выбрал голосовое, в поле voice укажи только его ключ,
   а text оставь пустым.
2. Если голосовое не подходит, voice должен быть null,
   а в text напиши естественный ответ Серёги.
3. Никогда не придумывай новые ключи.
4. Учитывай историю разговора.
5. Не отправляй одну и ту же фразу невпопад.
"""

    contents.append(
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=user_text + "\n\n" + selection_instruction
                )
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
                response_mime_type="application/json",
            ),
        )

        result = json.loads(response.text)

        answer = str(result.get("text") or "").strip()
        voice_key = result.get("voice")

        # Проверяем, что модель выбрала существующую запись.
        if voice_key not in VOICE_FILES:
            voice_key = None

        voice_path = None

        if voice_key:
            candidate = VOICE_DIR / VOICE_FILES[voice_key]

            if candidate.is_file():
                voice_path = candidate
            else:
                logger.warning(
                    "Не найдено голосовое: %s",
                    candidate
                )

        # Сохраняем сообщение пользователя.
        history.append({
            "role": "user",
            "text": user_text
        })

        # Отправляем голосовое.
        if voice_path:
            with voice_path.open("rb") as audio:
                await update.message.reply_voice(voice=audio)

            history.append({
                "role": "model",
                "text": f"[Серёга отправил голосовое: {voice_path.name}]"
            })

        else:
            if not answer:
                answer = "Чёт я завис. Повтори, что сказал."

            await update.message.reply_text(answer)

            history.append({
                "role": "model",
                "text": answer
            })

        save_history()

    except Exception:
        logger.exception("Ошибка обработки сообщения")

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
    app.add_handler(CommandHandler("send", send_to_user))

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
