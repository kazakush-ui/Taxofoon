import asyncio
import json
import logging
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton, WebAppInfo,
    InlineKeyboardMarkup, InlineKeyboardButton
)

# ==========================================
# НАСТРОЙКИ БОТА (заполните своими данными)
# ==========================================
BOT_TOKEN = "ВАШ_ТОКЕН_ОТ_BOTFATHER"
ADMIN_ID = 123456789  # Ваш личный числовой Telegram ID
WEBAPP_URL = "https://ВАШ_ЛОГИН.github.io/mogilev-taxi/"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Временное хранилище доступов водителей (на следующем этапе подключим базу данных)
driver_access = {}


def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🚕 Открыть Такси Могилёв", web_app=WebAppInfo(url=WEBAPP_URL))],
            [KeyboardButton(text="💳 Оплатить смену (Водитель)"), KeyboardButton(text="🎧 Чат поддержки")]
        ],
        resize_keyboard=True
    )


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer(
        "Добро пожаловать в **Такси Могилёв**!\n\n"
        "• Фиксированная поездка по городу — **10 BYN**\n"
        "• Тариф **Доставка** — **10 BYN**\n"
        "• Оплата наличными водителю\n\n"
        "Нажмите кнопку ниже, чтобы открыть приложение:",
        reply_markup=main_keyboard(),
        parse_mode="Markdown"
    )


# Прием данных о заказе из Mini App
@dp.message(F.web_app_data)
async def handle_webapp_data(message: types.Message):
    try:
        data = json.loads(message.web_app_data.data)
    except Exception:
        return

    if data.get("action") == "new_order":
        text = (
            f"🆕 **Новый заказ (Могилёв)**\n"
            f"📍 Откуда: {data.get('from')}\n"
            f"🏁 Куда: {data.get('to')}\n"
            f"💵 Цена: {data.get('price')} BYN (Наличные)\n"
            f"👤 Клиент: @{message.from_user.username or message.from_user.id}"
        )
        await message.answer("✅ Ваш заказ принят в поиск! Ожидайте уведомление о назначении машины.")
        await bot.send_message(ADMIN_ID, text, parse_mode="Markdown")


# Инструкция по оплате смены для водителя
@dp.message(F.text == "💳 Оплатить смену (Водитель)")
async def driver_pay_info(message: types.Message):
    await message.answer(
        "Для активации или продления доступа к заказам переведите взнос и **отправьте в этот чат скриншот чека**.\n"
        "Администратор проверит оплату и откроет доступ."
    )


# Прием скриншота оплаты от водителя и пересылка админу с кнопками
@dp.message(F.photo)
async def handle_payment_screenshot(message: types.Message):
    driver_id = message.from_user.id
    driver_name = message.from_user.full_name
    photo_id = message.photo[-1].file_id

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ +1 день", callback_data=f"approve_{driver_id}_1"),
            InlineKeyboardButton(text="✅ +7 дней", callback_data=f"approve_{driver_id}_7"),
            InlineKeyboardButton(text="✅ +14 дней", callback_data=f"approve_{driver_id}_14"),
        ],
        [
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{driver_id}")
        ]
    ])

    await bot.send_photo(
        chat_id=ADMIN_ID,
        photo=photo_id,
        caption=f"💰 **Чек об оплате смены**\nВодитель: {driver_name} (ID: `{driver_id}`)",
        reply_markup=kb,
        parse_mode="Markdown"
    )
    await message.answer("⏳ Скриншот отправлен администратору. Ожидайте подтверждения.")


# Обработка кнопок подтверждения доступа администратором
@dp.callback_query(F.data.startswith("approve_"))
async def approve_driver(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    driver_id = int(parts[1])
    days = int(parts[2])

    until = datetime.now() + timedelta(days=days)
    driver_access[driver_id] = until
    until_str = until.strftime("%d.%m.%Y %H:%M")

    await bot.send_message(
        driver_id,
        f"✅ **Доступ подтвержден!**\nВаша смена активна на **{days} дн.** (до {until_str}).",
        parse_mode="Markdown"
    )
    await callback.message.edit_caption(
        caption=f"{callback.message.caption}\n\n✅ **Одобрено на {days} дн.** (до {until_str})",
        parse_mode="Markdown"
    )
    await callback.answer("Доступ выдан!")


# Обработка кнопки отклонения администратором
@dp.callback_query(F.data.startswith("reject_"))
async def reject_driver(callback: types.CallbackQuery):
    driver_id = int(callback.data.split("_")[1])
    await bot.send_message(
        driver_id,
        "❌ Скриншот оплаты отклонен администратором. Проверьте данные или напишите в поддержку."
    )
    await callback.message.edit_caption(
        caption=f"{callback.message.caption}\n\n❌ **Отклонено**",
        parse_mode="Markdown"
    )
    await callback.answer("Отклонено")


# Кнопка чата поддержки
@dp.message(F.text == "🎧 Чат поддержки")
async def support_prompt(message: types.Message):
    await message.answer("Напишите ваш вопрос одним сообщением — оператор ответит вам в ближайшее время.")


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
