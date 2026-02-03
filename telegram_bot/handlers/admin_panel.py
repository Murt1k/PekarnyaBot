from io import BytesIO

from aiogram import Router, F, types
from aiogram.types import Message
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database import (
    get_all_admins, check_admins, get_all_products, add_admin, update_product,
    get_product_by_id, add_product, delete_product, get_orders_stats,
    get_users_count, get_products_count, RequestError
)
import os
from datetime import datetime
from pathlib import Path

admin_router = Router()

class AdminStates(StatesGroup):
    admin_panel = State()
    add_product_name = State()
    add_product_category = State()
    add_product_description = State()
    add_product_price = State()
    add_product_photo = State()
    edit_product_select = State()
    edit_product_name = State()
    edit_product_category = State()
    edit_product_description = State()
    edit_product_price = State()
    edit_product_photo = State()
    add_admin_id = State()

@admin_router.message(Command("panel"))
async def cmd_panel(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return
    
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Статистика", callback_data="admin_stats")
    builder.button(text="➕ Добавить товар", callback_data="admin_add_product")
    builder.button(text="✏️ Управление товарами", callback_data="admin_manage_products")
    builder.button(text="👥 Управление админами", callback_data="admin_manage_admins")
    builder.adjust(2)
    
    await message.answer(
        f"👨‍💼 *Админ-панель*\n\n"
        f"Добро пожаловать, {message.from_user.first_name}!",
        reply_markup=builder.as_markup(),
        parse_mode="Markdown"
    )
    await state.set_state(AdminStates.admin_panel)

@admin_router.callback_query(F.data == "admin_stats", AdminStates.admin_panel)
async def admin_stats(callback: types.CallbackQuery):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    orders_today = get_orders_stats("today")
    orders_week = get_orders_stats("week")
    orders_total = get_orders_stats("total")
    users_total = get_users_count()
    products_total = get_products_count()
    
    stats_text = (
        f"📊 *Статистика бота*\n\n"
        f"📦 *Заказы:*\n"
        f"• Сегодня: {len(orders_today)}, "
        f"Общая сумма: {sum([order.get('total_price') for order in orders_today])}\n"
        f"• Неделя: {len(orders_week)}, Общая сумма: {sum([order.get('total_price') for order in orders_week])}\n"
        f"• Всего: {len(orders_total)}, Общая сумма: {sum([order.get('total_price') for order in orders_total])}\n\n"
        f"👥 Пользователей: {users_total}\n"
        f"🛍️ Товаров: {products_total}"
    )

    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 В меню", callback_data="admin_panel_back")
    
    await callback.message.edit_text(
        stats_text,
        reply_markup=builder.as_markup(),
        parse_mode="Markdown"
    )
    await callback.answer()

@admin_router.callback_query(F.data == "admin_add_product", AdminStates.admin_panel)
async def admin_add_product_start(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    await callback.message.edit_text("📝 Введите название нового товара:")
    await state.set_state(AdminStates.add_product_name)
    await callback.answer()

@admin_router.message(AdminStates.add_product_name, F.text)
async def process_add_product_name(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    await state.update_data(product_name=message.text)
    await message.answer("🏷️ Введите категорию товара:")
    await state.set_state(AdminStates.add_product_category)

@admin_router.message(AdminStates.add_product_category, F.text)
async def process_add_product_category(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    await state.update_data(product_category=message.text)
    await message.answer("📄 Введите описание товара:")
    await state.set_state(AdminStates.add_product_description)

@admin_router.message(AdminStates.add_product_description, F.text)
async def process_add_product_description(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    await state.update_data(product_description=message.text)
    await message.answer("💰 Введите цену товара (число):")
    await state.set_state(AdminStates.add_product_price)

@admin_router.message(AdminStates.add_product_price, F.text)
async def process_add_product_price(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    try:
        price = int(message.text)
        await state.update_data(product_price=price)
        await message.answer("🖼️ Отправьте фото товара:")
        await state.set_state(AdminStates.add_product_photo)
    except ValueError:
        await message.answer("❌ Цена должна быть числом! Попробуйте снова:")

@admin_router.message(AdminStates.add_product_photo, F.photo)
async def process_add_product_photo(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    user_data = await state.get_data()
    
    photo = message.photo[-1]
    MAX_SIZE = 5 * 1024 * 1024  # 5 MB

    if photo.file_size > MAX_SIZE:
        await message.answer("❌ Фото слишком большое")
        return
    file = await message.bot.get_file(photo.file_id)
    photo_file = await message.bot.download_file(file.file_path)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_extension = file.file_path.split('.')[-1]
    filename = f"{timestamp}_{message.from_user.id}.{file_extension}"
    allowed_file_extensions = ["jpg", "jpeg", "png", "webp"]
    if file_extension not in allowed_file_extensions:
        await message.answer("Неверное расширение файла")
        return

    photo_file.seek(0)  # важно, чтобы DRF получил полный файл
    photo_file.name = filename

    try:
        add_product(
            user_data["product_name"],
            user_data["product_category"],
            user_data["product_description"],
            user_data["product_price"],
            photo_file
        )
    except RequestError as e:
        await message.answer(
            f"{e}",
            parse_mode="Markdown"
        )
        return
    
    await message.answer(
        f"✅ Товар *{user_data['product_name']}* успешно добавлен!\n"
        f"💾 Фото сохранено: {filename}",
        parse_mode="Markdown"
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 В меню", callback_data="admin_panel_back")
    await message.answer("Выберите действие:", reply_markup=builder.as_markup())
    await state.clear()

@admin_router.callback_query(F.data == "admin_manage_products", AdminStates.admin_panel)
async def admin_manage_products(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    products = get_all_products()
    if not products:
        builder = InlineKeyboardBuilder()
        builder.button(text="🔙 В меню", callback_data="admin_panel_back")
        await callback.message.edit_text(
            "📭 Нет товаров для управления",
            reply_markup=builder.as_markup()
        )
        return
    
    builder = InlineKeyboardBuilder()
    for product in products[:10]:
        product_id, name, price = product.get('id'), product.get('title'), product.get('price')
        builder.button(
            text=f"🛍️ {name[:25]} ({price}₽)", 
            callback_data=f"edit_product_{product_id}"
        )
    builder.button(text="🔙 В меню", callback_data="admin_panel_back")
    builder.adjust(1)
    
    products_text = "📋 *Выберите товар для управления:*\n\n" + "\n".join([
        f"• {p.get('title')[:30]}... - {p.get('price')}₽" for p in products[:8]
    ])
    
    await callback.message.edit_text(
        products_text,
        reply_markup=builder.as_markup(),
        parse_mode="Markdown"
    )
    await state.set_state(AdminStates.edit_product_select)
    await callback.answer()

@admin_router.callback_query(F.data.startswith("edit_product_"), AdminStates.edit_product_select)
async def edit_product_menu(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return
    product_id = int(callback.data.split("_")[2])
    
    # ✅ Заменили SELECT на get_product_by_id()
    product = get_product_by_id(product_id)
    
    if not product:
        await callback.answer("❌ Товар не найден!")
        return
    
    await state.update_data(edit_product_id=product_id)
    
    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Название", callback_data=f"edit_name_{product_id}")
    builder.button(text="🏷️ Категория", callback_data=f"edit_category_{product_id}")
    builder.button(text="📄 Описание", callback_data=f"edit_desc_{product_id}")
    builder.button(text="💰 Цена", callback_data=f"edit_price_{product_id}")
    builder.button(text="🖼️ Фото", callback_data=f"edit_photo_{product_id}")
    builder.button(text="🗑️ Удалить", callback_data=f"delete_product_{product_id}")
    builder.button(text="🔙 К товарам", callback_data="admin_manage_products")
    builder.adjust(2)
    
    product_info = (
        f"🛍️ *Товар #{product_id}*\n\n"
        f"📝 Название: {product.get('title')}\n"
        f"🏷️ Категория: {product.get('category_name') or 'Не указана'}\n"
        f"📄 Описание: {product.get('description') or 'Не указано'}\n"
        f"💰 Цена: {product.get('price')} ₽\n"
        f"🖼️ Фото: {product.get('image_file_name')}"
    )

    product_info = product_info.replace("_", r"\_")
    
    await callback.message.edit_text(
        product_info,
        reply_markup=builder.as_markup(),
        parse_mode="Markdown"
    )
    await callback.answer()

# ✅ ОБРАБОТЧИКИ РЕДАКТИРОВАНИЯ (без изменений)
@admin_router.callback_query(F.data.startswith("edit_name_"))
async def edit_name_prompt(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    product_id = int(callback.data.split("_")[2])
    await state.update_data(edit_product_id=product_id, editing_field="name")
    await callback.message.edit_text(f"✏️ Введите новое *название* для товара #{product_id}:", parse_mode="Markdown")
    await state.set_state(AdminStates.edit_product_name)

@admin_router.callback_query(F.data.startswith("edit_category_"))
async def edit_category_prompt(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    product_id = int(callback.data.split("_")[2])
    await state.update_data(edit_product_id=product_id, editing_field="category")
    await callback.message.edit_text(f"🏷️ Введите новую *категорию* для товара #{product_id}:", parse_mode="Markdown")
    await state.set_state(AdminStates.edit_product_category)

@admin_router.callback_query(F.data.startswith("edit_desc_"))
async def edit_desc_prompt(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    product_id = int(callback.data.split("_")[2])
    await state.update_data(edit_product_id=product_id, editing_field="description")
    await callback.message.edit_text(f"📄 Введите новое *описание* для товара #{product_id}:", parse_mode="Markdown")
    await state.set_state(AdminStates.edit_product_description)

@admin_router.callback_query(F.data.startswith("edit_price_"))
async def edit_price_prompt(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    product_id = int(callback.data.split("_")[2])
    await state.update_data(edit_product_id=product_id, editing_field="price")
    await callback.message.edit_text(f"💰 Введите новую *цену* (число) для товара #{product_id}:", parse_mode="Markdown")
    await state.set_state(AdminStates.edit_product_price)

@admin_router.callback_query(F.data.startswith("edit_photo_"))
async def edit_photo_prompt(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    product_id = int(callback.data.split("_")[2])
    await state.update_data(edit_product_id=product_id, editing_field="photo")
    await callback.message.edit_text(f"🖼️ Отправьте новое *фото* для товара #{product_id}:", parse_mode="Markdown")
    await state.set_state(AdminStates.edit_product_photo)

# ✅ ОБРАБОТЧИКИ СОХРАНЕНИЯ (используют update_product())
@admin_router.message(AdminStates.edit_product_name)
async def save_name(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    user_data = await state.get_data()
    product_id = user_data["edit_product_id"]
    update_product(product_id, name=message.text)
    await message.answer(f"✅ Название товара #{product_id} обновлено!")
    await show_product_menu(message, product_id)
    await state.clear()

@admin_router.message(AdminStates.edit_product_category)
async def save_category(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    user_data = await state.get_data()
    product_id = user_data["edit_product_id"]
    update_product(product_id, category=message.text)
    await message.answer(f"✅ Категория товара #{product_id} обновлена!")
    await show_product_menu(message, product_id)
    await state.clear()

@admin_router.message(AdminStates.edit_product_description)
async def save_description(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    user_data = await state.get_data()
    product_id = user_data["edit_product_id"]
    update_product(product_id, description=message.text)
    await message.answer(f"✅ Описание товара #{product_id} обновлено!")
    await show_product_menu(message, product_id)
    await state.clear()

@admin_router.message(AdminStates.edit_product_price)
async def save_price(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    user_data = await state.get_data()
    product_id = user_data["edit_product_id"]
    try:
        price = int(message.text)
        update_product(product_id, price=price)
        await message.answer(f"✅ Цена товара #{product_id} обновлена: {price}₽")
    except ValueError:
        await message.answer("❌ Цена должна быть числом!")
    await show_product_menu(message, product_id)
    await state.clear()

@admin_router.message(AdminStates.edit_product_photo, F.photo)
async def save_photo(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    user_data = await state.get_data()
    product_id = user_data["edit_product_id"]
    
    # # ✅ Заменили SELECT на get_product_by_id()
    # product = get_product_by_id(product_id)
    # old_photo = product[5] if product else None
    # if old_photo and os.path.exists(f"./static/image/{old_photo}"):
    #     os.remove(f"./static/image/{old_photo}")

    # Сохраняем новое
    photo = message.photo[-1]
    file = await message.bot.get_file(photo.file_id)
    photo_file = await message.bot.download_file(file.file_path)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_extension = file.file_path.split('.')[-1]
    filename = f"{timestamp}_{message.from_user.id}.{file_extension}"
    allowed_file_extensions = ["jpg", "jpeg", "png", "webp"]
    if file_extension not in allowed_file_extensions:
        await message.answer("Неверное расширение файла")
        return

    photo_file.seek(0)  # важно, чтобы DRF получил полный файл
    photo_file.name = filename

    update_product(product_id, photo=photo_file)
    await message.answer(f"✅ Фото товара #{product_id} обновлено: {filename}")
    await show_product_menu(message, product_id)
    await state.clear()

@admin_router.callback_query(F.data == "admin_manage_products")
async def back_to_products(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    await admin_manage_products(callback, state)

@admin_router.callback_query(F.data.startswith("delete_product_"))
async def delete_product_handler(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    product_id = int(callback.data.split("_")[2])
    
    # ✅ Заменили SELECT+DELETE на delete_product()
    photo_filename = delete_product(product_id)
    """
    if photo_filename and os.path.exists(f"./static/image/{photo_filename}"):
        os.remove(f"./static/image/{photo_filename}")
    """
    
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 К товарам", callback_data="admin_manage_products")
    builder.button(text="🏠 В меню", callback_data="admin_panel_back")
    builder.adjust(1)
    
    await callback.message.edit_text(
        f"✅ Товар #{product_id} успешно удален!",
        reply_markup=builder.as_markup()
    )
    await callback.answer("🗑️ Товар удален!", show_alert=True)

@admin_router.callback_query(F.data == "admin_manage_admins", AdminStates.admin_panel)
async def admin_manage_admins(callback: types.CallbackQuery):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    admins = get_all_admins()
    
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Добавить админа", callback_data="add_admin")
    builder.button(text="🔙 В меню", callback_data="admin_panel_back")
    builder.adjust(1)
    
    admins_text = f"👥 *Администраторы* ({len(admins)}):\n\n" + "\n".join([
        f"• `{admin_id}`" for admin_id in admins[:10]
    ]) or "• Нет админов"
    
    await callback.message.edit_text(
        admins_text,
        reply_markup=builder.as_markup(),
        parse_mode="Markdown"
    )
    await callback.answer()

@admin_router.callback_query(F.data == "add_admin")
async def add_admin_prompt(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    await callback.message.edit_text("👤 Введите Telegram ID нового администратора:")
    await state.set_state(AdminStates.add_admin_id)
    await callback.answer()

@admin_router.message(AdminStates.add_admin_id)
async def process_add_admin_id(message: types.Message, state: FSMContext):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    try:
        admin_id = int(message.text)
        add_admin(admin_id)
        await message.answer(f"✅ Пользователь `{admin_id}` назначен администратором!", parse_mode="Markdown")
    except ValueError:
        await message.answer("❌ Неверный формат ID! Введите число.")
    
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 В меню", callback_data="admin_panel_back")
    await message.answer("Готово:", reply_markup=builder.as_markup())
    await state.clear()

@admin_router.callback_query(F.data == "admin_panel_back")
async def admin_panel_back(callback: types.CallbackQuery, state: FSMContext):
    if not check_admins(callback.from_user.id):
        await callback.message.answer("❌ У вас нет доступа к админ-панели!")
        return

    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Статистика", callback_data="admin_stats")
    builder.button(text="➕ Добавить товар", callback_data="admin_add_product")
    builder.button(text="✏️ Управление товарами", callback_data="admin_manage_products")
    builder.button(text="👥 Управление админами", callback_data="admin_manage_admins")
    builder.adjust(2)
    
    await callback.message.edit_text(
        "👨‍💼 *Админ-панель*",
        reply_markup=builder.as_markup(),
        parse_mode="Markdown"
    )
    await state.set_state(AdminStates.admin_panel)
    await callback.answer()

# ✅ Новая вспомогательная функция (без SQL)
async def show_product_menu(message: types.Message, product_id: int):
    if not check_admins(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return

    """Показать меню товара после редактирования"""
    product = get_product_by_id(product_id)
    if not product:
        await message.answer("❌ Товар не найден!")
        return
    
    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Название", callback_data=f"edit_name_{product_id}")
    builder.button(text="🏷️ Категория", callback_data=f"edit_category_{product_id}")
    builder.button(text="📄 Описание", callback_data=f"edit_desc_{product_id}")
    builder.button(text="💰 Цена", callback_data=f"edit_price_{product_id}")
    builder.button(text="🖼️ Фото", callback_data=f"edit_photo_{product_id}")
    builder.button(text="🗑️ Удалить", callback_data=f"delete_product_{product_id}")
    builder.button(text="🔙 К товарам", callback_data="admin_manage_products")
    builder.adjust(2)

    product_info = (
        f"🛍️ *Товар #{product_id}*\n\n"
        f"📝 Название: {product.get('title')}\n"
        f"🏷️ Категория: {product.get('category_name') or 'Не указана'}\n"
        f"📄 Описание: {product.get('description') or 'Не указано'}\n"
        f"💰 Цена: {product.get('price')} ₽\n"
        f"🖼️ Фото: {product.get('image_file_name')}"
    )

    product_info = product_info.replace("_", r"\_")
    
    await message.answer(
        product_info,
        reply_markup=builder.as_markup(),
        parse_mode="Markdown"
    )
