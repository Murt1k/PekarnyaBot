from aiogram import types
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

def make_inlines_kb(kb: list[tuple], row_width=1) -> InlineKeyboardMarkup:
	"""
	Принимает список кортежей, где 1 элемент - текст кнопки, 2 - callback_data

	row_width - количество столбцов
	"""
	builder = InlineKeyboardBuilder()

	for i in kb:
		builder.add(
			types.InlineKeyboardButton(
				text=i[0],
				callback_data=i[1]
			)
		)

	builder.adjust(row_width)

	return builder.as_markup()

def main_kb() -> ReplyKeyboardMarkup:
    main_kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🛒 Каталог товаров")],
            [KeyboardButton(text="🧺 Моя корзина")],
            [KeyboardButton(text="📋 Мои заказы")],
            [KeyboardButton(text="ℹ️ Помощь")]
        ],
        resize_keyboard=True
    )

    return main_kb
    