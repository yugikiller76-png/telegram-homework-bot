import json
import os
from datetime import datetime

from telegram import Update
from telegram.ext import (
    Application,
    ContextTypes,
    MessageHandler,
    filters
)

from apscheduler.schedulers.asyncio import AsyncIOScheduler

BOT_TOKEN = os.getenv("BOT_TOKEN")

DATA_FILE = "messages.json"
GROUPS_FILE = "groups.json"


def load_json(file_name):
    if not os.path.exists(file_name):
        return {}

    with open(file_name, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(file_name, data):
    with open(file_name, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


messages_data = load_json(DATA_FILE)
groups_data = load_json(GROUPS_FILE)


async def save_group(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type in ["group", "supergroup"]:
        group_id = str(update.effective_chat.id)
        groups_data[group_id] = update.effective_chat.title
        save_json(GROUPS_FILE, groups_data)


async def receive_message(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if update.effective_chat.type != "private":
        await save_group(update, context)
        return

    text = update.message.text.strip()

    if not (
        text.startswith("واجب")
        or text.startswith("الواجب")
    ):
        return

    user = update.effective_user
    user_id = str(user.id)

    if user_id not in messages_data:
        messages_data[user_id] = {
            "name": user.full_name,
            "messages": []
        }

    messages_data[user_id]["messages"].append(text)

    save_json(DATA_FILE, messages_data)

    await update.message.reply_text(
        "تم استلام الواجب بنجاح."
    )


async def send_weekly_report(app):

    if not groups_data:
        return

    report = "📋 التقرير الأسبوعي\n\n"

    for user_id, data in messages_data.items():

        report += f"👤 {data['name']}\n"

        for i, msg in enumerate(data["messages"], start=1):
            report += f"{i}. {msg}\n"

        if len(data["messages"]) < 5:
            report += (
                f"\n⚠️ أرسل فقط "
                f"{len(data['messages'])} من أصل 5 رسائل مطلوبة.\n"
            )

        report += "\n-------------------\n\n"

    if not messages_data:
        report += "لا توجد واجبات لهذا الأسبوع."

    for group_id in groups_data:
        try:
            await app.bot.send_message(
                chat_id=int(group_id),
                text=report
            )
        except Exception as e:
            print(e)

    messages_data.clear()
    save_json(DATA_FILE, messages_data)


async def scheduled_job():
    global application
    await send_weekly_report(application)


application = (
    Application.builder()
    .token(BOT_TOKEN)
    .build()
)

application.add_handler(
    MessageHandler(
        filters.TEXT,
        receive_message
    )
)

scheduler = AsyncIOScheduler()

# Thursday at 21:00 UTC
scheduler.add_job(
    scheduled_job,
    "cron",
    day_of_week="thu",
    hour=18,
    minute=0
)

scheduler.start()

application.run_polling()