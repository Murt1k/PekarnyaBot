import requests
from datetime import datetime, timedelta
import logging
from config_reader import config

auth_key = config.auth_key.get_secret_value()
headers={"Authorization": auth_key}

url = 'http://api:8000/'

logger = logging.getLogger(__name__)

class RequestError(Exception):
    pass

def get_all_products():
    """Получить все товары из каталога"""
    # cur.execute("SELECT * FROM products ORDER BY id")
    response = requests.get(f"{url}/api/products/", headers=headers)
    logger.info(response.text)
    return response.json()

def get_product_by_id(product_id):
    """Получить товар по ID"""
    response = requests.get(f"{url}/api/products/{product_id}", headers=headers)
    logger.info(response.text)
    return response.json()

def add_product(title, category, description, price, image):
    category_id = get_category_id(category)

    files = {
        "image": (image.name, image, "image/jpeg")  # content_type можно менять динамически
    }

    data = {
        "title": title,
        "description": description,
        "price": price,
        "discount": 0.0,
        "category": category_id
    }

    response = requests.post(f"{url}/api/products/", data, files=files, headers=headers)

    if response.status_code != 201:
        raise RequestError(response.text)

    logger.info(response.text)
    return response.json()

def update_product(product_id, **kwargs):
    """Обновить данные товара"""
    # fields = []
    # values = []
    # for key, value in kwargs.items():
    #     if key in ['name', 'category', 'description', 'price', 'photo']:
    #         fields.append(f"{key} = ?")
    #         values.append(value)
    # values.append(product_id)
    #
    # if fields:
    #     query = f"UPDATE products SET {', '.join(fields)} WHERE id = ?"
    #     cur.execute(query, values)
    #     conn.commit()
    data = {}
    files = None
    for key, value in kwargs.items():
        if key == 'name':
            data['title'] = value
        if key == 'description':
            data['description'] = value
        if key == 'price':
            data['price'] = value
        if key == 'photo':
            files = {
                "image": (value.name, value, "image/jpeg")  # content_type можно менять динамически
            }
        if key == 'category':
            category_id = get_category_id(value)
            data['category'] = category_id
    if files:
        requests.patch(f"{url}/api/products/{product_id}/", data, files=files, headers=headers)
    else:
        requests.patch(f"{url}/api/products/{product_id}/", data, headers=headers)


def delete_product(product_id):
    """Удалить товар из БД и вернуть имя файла фото"""
    requests.delete(f"{url}/api/products/{product_id}/", headers=headers)
    return None

def add_user(telegram_id, name=None, number=None, address=None, role="user"):
    """Добавить пользователя (не дублирует)"""
    data = {
        "id": telegram_id,
        "is_admin": False,
        "is_blocked": False,
    }
    # cur.execute("""
    #     INSERT OR IGNORE INTO users (telegram_id, name, number, address, role)
    #     VALUES (?, ?, ?, ?, ?)
    # """, (telegram_id, name, number, address, role))
    # conn.commit()

    requests.post(f"{url}/users/", data, headers=headers)

def update_user_info(telegram_id, name, number, address):
    """Обновить информацию пользователя"""
    pass

def get_user_id(telegram_id):
    """Получить ID пользователя по telegram_id"""
    response = requests.get(f"{url}/users/{telegram_id}/", headers=headers)
    user = response.json()
    if not user:
        return None
    return user.get('id')

def get_all_admins():
    """Получить всех администраторов (telegram_id)"""
    response = requests.get(f"{url}/users/", headers=headers)
    return [i.get('id') for i in response.json()]

def check_admins(telegram_id):
    """Проверить, является ли пользователь админом"""
    response = requests.get(f"{url}/users/{telegram_id}/", headers=headers)
    user = response.json()
    if not user:
        return False
    return user.get('is_admin')

def add_admin(telegram_id):
    """Сделать пользователя администратором"""
    data = {
        "id": telegram_id,
        "is_admin": True,
        "is_blocked": False,
    }
    requests.post(f"{url}/users/", data, headers=headers)

def add_order(products_list, telegram_id, comment="", name=None, number=None, address=None):
    """Добавить заказ в БД и вернуть его ID"""
    # Добавляем/получаем пользователя
    user_id = get_user_id(telegram_id)
    if not user_id:
        add_user(telegram_id, name, number, address)
        user_id = get_user_id(telegram_id)
    data = {
        'user': user_id,
        'products': products_list,
        'created_at': datetime.now().isoformat()
    }
    
    # # Сохраняем заказ
    # order_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    #
    # cur.execute("""
    #     INSERT INTO orders (products, user, comment, data_create)
    #     VALUES (?, ?, ?, ?)
    # """, (products_text, telegram_id, comment, order_date))
    # conn.commit()
    # return cur.lastrowid
    response = requests.post(f"{url}/api/order_create/", json=data, headers=headers)

    if response.status_code not in [200, 201]:
        raise RequestError("Произошла ошибки при создании заказа")

    return response.json()


def get_orders_stats(period="today"):
    """Получить статистику заказов"""
    today = datetime.now().date()
    week_ago = datetime.now() - timedelta(days=7)
    month_ago = datetime.now() - timedelta(days=30)

    response = requests.get(f"{url}/api/orders/", headers=headers)
    orders = response.json()

    results = []

    for order in orders:
        order_dt = datetime.fromisoformat(
            order["created_at"].replace("Z", "+00:00")
        ).replace(tzinfo=None)

        if period == "today" and order_dt.date() == today:
            results.append(order)

        elif period == "week" and order_dt >= week_ago:
            results.append(order)

        elif period == "month" and order_dt >= month_ago:
            results.append(order)

        elif period == "total":
            results.append(order)

    return results

def get_users_count():
    """Количество пользователей"""
    response = requests.get(f"{url}/users/", headers=headers)
    return len(response.json())

def get_products_count():
    """Количество товаров"""
    response = requests.get(f"{url}/api/products/", headers=headers)
    return len(response.json())

def get_all_categories():
    # cur.execute("SELECT DISTINCT category FROM products WHERE category IS NOT NULL ORDER BY category")
    # categories = [row[0] for row in cur.fetchall()]
    response = requests.get(f"{url}/api/categories/", headers=headers)
    logger.info(response.text)
    # print(response.text, flush=True)
    return response.json()

def get_products_where_category(category_title):
    # cur.execute("SELECT * FROM products WHERE category = ? ORDER BY id", (selected_category,))
    # category_products = cur.fetchall()
    response = requests.get(f"{url}/api/products_by_category/{category_title}/", headers=headers)

    return response.json()

def create_category(title):
    data = {
        "title": title
    }

    response = requests.post(f"{url}/api/categories/", data, headers=headers)

    return response.json()

def get_category_id(category):
    category_id = None
    categories = get_all_categories()
    for cat in categories:
        if cat.get('title') == category:
            category_id = cat.get('id')
    if not category_id:
        category_id = create_category(category).get('id')

    return category_id
