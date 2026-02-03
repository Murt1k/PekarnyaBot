import requests
from aiogram import Router, F, types
from aiogram.filters import Command
from aiogram.types import Message, FSInputFile, InputMediaPhoto, ReplyKeyboardMarkup, KeyboardButton, BufferedInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database import *
from keyboards.kb import *
from config_reader import config

from io import BytesIO

router = Router()

image_url = f"http://api:8000/"

auth_key = config.auth_key.get_secret_value()

class Menu(StatesGroup):
    category_select = State()
    products_list = State()
    product_card = State()
    order_name = State()
    order_phone = State()
    order_address = State()
    order_comment = State()

@router.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await message.answer("🍞 *Добро пожаловать в Страну-Пекарня!*", reply_markup=main_kb(), parse_mode="Markdown")
    await state.clear()

@router.message(F.text == "🛒 Каталог товаров")
async def open_categories(message: types.Message, state: FSMContext):
    categories = get_all_categories()
    
    if not categories:
        await message.answer("📭 Категории не найдены!")
        return
    
    builder = InlineKeyboardBuilder()
    for i, category in enumerate(categories[:10]):
        builder.button(text=f"📁 {category.get('title')}", callback_data=f"category_{category.get('id')}")
    builder.button(text="🏠 Главное меню", callback_data="main_menu").adjust(1)
    
    user_data = await state.get_data()
    
    await message.answer(
        f"📂 *Категории:*",
        reply_markup=builder.as_markup(),
        parse_mode="Markdown"
    )

# ✅ 1. КАТЕГОРИЯ → СПИСОК ТОВАРОВ
@router.callback_query(F.data.startswith("category_"))
async def select_category(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(Menu.products_list)
    category_index = int(callback.data.split("_")[1])
    
    categories = get_all_categories()
    
    # if category_index >= len(categories):
    #     await callback.answer("❌ Категория не найдена!")
    #     return
    selected_category = None
    for category in categories:
        if category.get('id') == category_index:
            selected_category = category

    if not selected_category:
        await callback.answer("❌ Категория не найдена!")
        return

    category_products = get_products_where_category(selected_category.get('title'))
    
    # Сохраняем данные категории
    user_data = await state.get_data()
    existing_order_list = user_data.get("order_list", [])
    
    await state.update_data(
        category_products=category_products,
        products_step=0,
        current_category=selected_category,
        order_list=existing_order_list
    )
    
    await show_products_list(callback, 0, state)

# ✅ 2. СПИСОК ТОВАРОВ (10 на странице)
async def show_products_list(callback: types.CallbackQuery, page: int, state):
    user_data = await state.get_data()
    category_products = user_data["category_products"]
    current_category = user_data["current_category"]
    
    products_per_page = 10
    total_pages = (len(category_products) + products_per_page - 1) // products_per_page
    start_idx = page * products_per_page
    end_idx = min(start_idx + products_per_page, len(category_products))
    
    builder = InlineKeyboardBuilder()
    
    # Кнопки товаров
    for product in category_products[start_idx:end_idx]:
        name = product.get('title')[:25] + "..." if len(product.get('title')) > 25 else product.get('title')
        builder.button(
            text=f"🍞 {name} - {product.get('price')}₽",
            callback_data=f"product_{product.get('id')}_{page}"
        )
    
    # Навигация
    nav_builder = InlineKeyboardBuilder()
    if page > 0:
        nav_builder.button(text="◀️", callback_data=f"products_page_{page-1}")
    nav_builder.button(text=f"🛒({sum(item['quantity'] for item in user_data.get('order_list', []))})", callback_data="new_order")
    if page < total_pages - 1:
        nav_builder.button(text="▶️", callback_data=f"products_page_{page+1}")
    nav_builder.adjust(3)
    builder.row(*nav_builder.buttons)  # ✅ ПРАВИЛЬНО!
    
    builder.button(text="🔙 Категории", callback_data="back_categories")
    builder.button(text="🏠 Главное меню", callback_data="main_menu").adjust(2)
    
    text = f"🍞 *{current_category.get('title')}*\n({len(category_products)} товаров)\n\n📄 Страница {page+1}/{total_pages}"

    await callback.message.answer(
        text=text,
        reply_markup=builder.as_markup()
    )
    await state.update_data(products_step=page)

# ✅ 3. НАВИГАЦИЯ ПО ТОВАРАМ
@router.callback_query(F.data.startswith("products_page_"))
async def products_page(callback: types.CallbackQuery, state: FSMContext):
    page = int(callback.data.split("_")[2])
    await show_products_list(callback, page, state)
    await callback.answer()

# ✅ 4. КАРТОЧКА ТОВАРА
@router.callback_query(F.data.startswith("product_"))
async def show_product_card(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(Menu.product_card)
    product_id = int(callback.data.split("_")[1])
    page = int(callback.data.split("_")[2])
    
    user_data = await state.get_data()
    category_products = user_data["category_products"]
    product = next((p for p in category_products if p.get('id') == product_id), None)

    await state.update_data(current_product_page=page)

    text = (
        f"{product.get('title')}\n\n"
        f"{product.get('description') or 'Описание отсутствует'}\n\n"
        f"💰 {product.get('price')} ₽"
    )

    response = requests.get(
        f"{image_url}/api/product_image/{product.get('id')}",
        headers={"Authorization": auth_key},
        timeout=10
    )
    response.raise_for_status()

    photo_bytes = response.content
    # Вариант 1: BufferedInputFile (рекомендуется для байтов)
    input_file = BufferedInputFile(photo_bytes, filename=product['image_file_name'])

    new_media = InputMediaPhoto(
        media=input_file,
        caption=text,
    )

    cart_count = sum(item["quantity"] for item in user_data.get("order_list", []))

    builder = InlineKeyboardBuilder()
    builder.button(text=f"🛒 Добавить ({cart_count})", callback_data=f"add_product_{product_id}")
    builder.button(text="🔙 К товарам", callback_data=f"back_products_{page}")
    builder.button(text="🏠 Главное меню", callback_data="main_menu").adjust(2)

    await callback.bot.edit_message_media(
        chat_id=callback.message.chat.id,
        message_id=callback.message.message_id,
        media=new_media,
        reply_markup=builder.as_markup()
    )
    await callback.answer()

# ✅ 5. НАЗАД К ТОВАРАМ - РАБОТАЕТ!
@router.callback_query(F.data.startswith("back_products_"))
async def back_to_products(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(Menu.products_list)
    page = int(callback.data.split("_")[2])
    await show_products_list(callback, page, state)
    await callback.answer()

# ✅ 6. ДОБАВИТЬ ИЗ КАРТОЧКИ
@router.callback_query(F.data.startswith("add_product_"))
async def add_product_card(callback: types.CallbackQuery, state: FSMContext):
    product_id = int(callback.data.split("_")[2])
    user_data = await state.get_data()
    category_products = user_data["category_products"]
    order_list = user_data.get("order_list", [])
    
    product = next((p for p in category_products if p.get('id') == product_id), None)
    if product:
        for item in order_list:
            if item["id"] == product_id:
                item["quantity"] += 1
                break
        else:
            order_list.append({"id": product_id, "name": product.get('title'), "price": product.get('price'), "quantity": 1})
        await state.update_data(order_list=order_list)
    
    cart_count = sum(item["quantity"] for item in order_list)
    await callback.answer(f"✅ {product.get('title')} добавлен!\n🛒 Всего: {cart_count}", show_alert=True)

# ✅ 7. КОРЗИНА - ПОЛНАЯ
@router.message(F.text.in_(["🧺 Моя корзина"]))
@router.callback_query(F.data == "new_order")
async def show_cart(callback, state: FSMContext):
    user_data = await state.get_data()
    order_list = user_data.get("order_list", [])
    
    if not order_list:
        await callback.answer("🛒 Корзина пуста!", show_alert=True)
        return
    
    total_sum = sum(item["price"] * item["quantity"] for item in order_list)
    text = "🛒 *Корзина:*\n\n"
    for i, item in enumerate(order_list, 1):
        item_total = item["price"] * item["quantity"]
        text += f"{i}. {item['name']} ×{item['quantity']} = {item_total:,}₽\n"
    text += f"\n💰 *Итого: {total_sum:,}₽*"
    
    builder = InlineKeyboardBuilder()
    for i, item in enumerate(order_list):
        builder.button(text=f"❌ {item['name']} ({item['quantity']})", callback_data=f"remove_item_{i}")
    builder.button(text="🔙 Продолжить покупки", callback_data="continue_shopping")
    builder.button(text="✅ Оформить заказ", callback_data="confirm_order").adjust(1)
    
    try:
        await callback.message.answer(text, parse_mode="Markdown", reply_markup=builder.as_markup())
        await callback.answer()
    except:
        await callback.answer(text, parse_mode="Markdown", reply_markup=builder.as_markup())

# ✅ 8. УДАЛЕНИЕ ИЗ КОРЗИНЫ - РАБОТАЕТ!
@router.callback_query(F.data.startswith("remove_item_"))
async def remove_item(callback: types.CallbackQuery, state: FSMContext):
    index = int(callback.data.split("_")[2])
    user_data = await state.get_data()
    order_list = user_data.get("order_list", [])
    
    if 0 <= index < len(order_list):
        removed = order_list.pop(index)
        await state.update_data(order_list=order_list)
        
        if not order_list:
            await callback.message.edit_text("🛒 Корзина пуста!")
        else:
            total_sum = sum(item["price"] * item["quantity"] for item in order_list)
            text = "🛒 *Корзина:*\n\n"
            for i, item in enumerate(order_list, 1):
                item_total = item["price"] * item["quantity"]
                text += f"{i}. {item['name']} ×{item['quantity']} = {item_total:,}₽\n"
            text += f"\n💰 *Итого: {total_sum:,}₽*"
            
            builder = InlineKeyboardBuilder()
            for i, item in enumerate(order_list):
                builder.button(text=f"❌ {item['name']} ({item['quantity']})", callback_data=f"remove_item_{i}")
            builder.button(text="🔙 Продолжить покупки", callback_data="continue_shopping")
            builder.button(text="✅ Оформить заказ", callback_data="confirm_order").adjust(1)
            
            await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=builder.as_markup())
        
        await callback.answer(f"🗑️ {removed['name']} удален!")
    else:
        await callback.answer("Ошибка!")

# ✅ 9. ПРОДОЛЖИТЬ ПОКУПКИ - РАБОТАЕТ!
@router.callback_query(F.data == "continue_shopping")
async def continue_shopping(callback: types.CallbackQuery, state: FSMContext):
    user_data = await state.get_data()
    if "products_step" in user_data:
        page = user_data["products_step"]
        await show_products_list(callback, page, state)
    else:
        await callback.message.delete()
        await callback.answer()
    await callback.answer("🔙 Продолжаем покупки")

# Остальные обработчики...
@router.callback_query(F.data.in_(["back_categories", "main_menu"]))
async def navigation(callback: types.CallbackQuery, state: FSMContext):
    if callback.data == "back_categories":
        await open_categories(callback.message, state)
    else:
        await callback.message.answer("🏠 Главное меню", reply_markup=main_kb())
    await callback.answer()

@router.callback_query(F.data == "confirm_order")
async def confirm_order(callback: types.CallbackQuery, state: FSMContext):
    user_data = await state.get_data()
    order_list = user_data.get("order_list", [])
    
    if not order_list:
        await callback.answer("🛒 Корзина пустая", show_alert=True)
        return

    await callback.message.edit_text("👤 Введите ваше имя:")
    await state.set_state(Menu.order_name)
    await callback.answer()

@router.message(Menu.order_name)
async def process_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text)
    await message.answer("📱 Введите номер телефона (без +):")
    await state.set_state(Menu.order_phone)

@router.message(Menu.order_phone)
async def process_phone(message: types.Message, state: FSMContext):
    await state.update_data(phone=message.text)
    await message.answer("📍 Введите адрес доставки:")
    await state.set_state(Menu.order_address)

@router.message(Menu.order_address)
async def process_address(message: types.Message, state: FSMContext):
    await state.update_data(address=message.text)
    await message.answer("💬 Комментарий к заказу (необязательно, /skip для пропуска):")
    await state.set_state(Menu.order_comment)

@router.message(Menu.order_comment)
async def process_comment(message: types.Message, state: FSMContext):
    user_data = await state.get_data()
    order_list = user_data.get("order_list", [])
    
    if not order_list:
        await message.answer("🛒 Корзина пустая", show_alert=True)
        return
    
    # Сохраняем комментарий
    comment = message.text if message.text != "/skip" else ""
    name = user_data["name"]
    phone = user_data["phone"]
    address = user_data["address"]
    
    # Форматируем заказ для БД
    products_text = "; ".join([f"{item['name']} x{item['quantity']}" for item in order_list])
    products_list = [
        {
            'product': item.get('id'),
            'quantity': item.get('quantity'),
        } for item in order_list
    ]
    total_sum = sum(item["price"] * item["quantity"] for item in order_list)
    try:
        order = add_order(products_list, message.from_user.id, comment, name, phone, address)
    except RequestError as e:
        await message.answer(str(e))
        return
    
    # Отправляем пользователю
    await message.answer(
        f"✅ *Заказ #{order.get('id')} принят!*\n\n"
        f"Оператор позвонит с номера *89008009988* для подтверждения.\n"
        f"Сумма заказа: *{order.get('total_price'):,} ₽*\n\n"
        f"📋 Заказ:\n{products_text}",
        parse_mode="Markdown"
    )
    
    # Уведомляем админов
    admin_text = (
        f"🆕 *Новый заказ #{order.get('id')}!*\n\n"
        f"🛒 {products_text}\n"
        f"💰 Сумма: {order.get('total_price'):,} ₽\n"
        f"👤 {name}\n"
        f"📱 {phone}\n"
        f"📍 {address}\n"
        f"💬 {comment}\n"
        f"🆔 Пользователь: {message.from_user.id}"
    )
    
    for user_id in get_all_admins():
        await message.bot.send_message(user_id, admin_text, parse_mode="Markdown")
    
    await state.clear()

    await message.answer("🏠 Главное меню", reply_markup=main_kb())

@router.message(F.text.in_(["🧺 Моя корзина", "📋 Мои заказы", "ℹ️ Помощь"]))
async def other_buttons(message: types.Message):
    await message.answer("Функция в разработке")
