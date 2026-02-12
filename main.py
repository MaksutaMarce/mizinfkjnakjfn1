"""
Telegram бот для оформления подписок на цифровые сервисы
Используется: Python + aiogram 3.x + SQLite
"""

# ========== НАСТРОЙКИ ==========
# ⚠️ ЗАМЕНИТЕ ЭТИ ДАННЫЕ НА СВОИ ⚠️

# Токен вашего бота от @BotFather
BOT_TOKEN = "8543435535:AAHB2UriKDy4opEimfbJ_1Vayv_926s_g80"

# ID администраторов (можно получить у бота @userinfobot)
ADMIN_IDS = [5265138968, 6392591727, 6129371396]  # Замените на реальные ID

# Цены на подписки в рублях
PRICES = {
    "spotify": {
        "1": 239,
        "3": 449,
        "6": 1099,
        "12": 1699
    },
    "soundcloud": {
        "1": 239,
        "3": 449,
        "6": 1099,
        "12": 1699
    }
}

# Тексты сообщений
TEXTS = {
    "start": "👋 Добро пожаловать! На какой сервис вы хотите оформить подписку?",
    "select_service": "🎵 Выберите сервис:",
    "select_account_type": "👤 На какой аккаунт вы хотите оформить подписку?",
    "enter_email": "📧 Пожалуйста, отправьте email вашего аккаунта:",
    "enter_password": "🔑 Теперь отправьте пароль:",
    "select_period": "📅 Выберите срок подписки:",
    "price_info": "💳 Стоимость: {price} руб.",
    "send_payment": "💳 Оплатите {price} руб. и отправьте скриншот оплаты.\n\nРеквизиты для оплаты:\n2200 7020 6500 9149\n\n⚠️ ВАЖНО: В комментарии к платежу укажите ваш ID: {user_id}",
    "payment_received": "✅ Скриншот получен! Заявка отправлена администраторам на проверку.",
    "order_created": "📝 Заявка #{order_id} создана. Ожидайте подтверждения.",
    "admin_notification": "🆕 Новая заявка!\n\nID заявки: #{order_id}\nПользователь: @{username} (ID: {user_id})\nСервис: {service}\nТип: {account_type}\nСрок: {period} мес.\nЦена: {price} руб.\n\nДанные аккаунта:\nEmail: {email}\nПароль: {password}",
    "admin_notification_new": "🆕 Новая заявка!\n\nID заявки: #{order_id}\nПользователь: @{username} (ID: {user_id})\nСервис: {service}\nТип: {account_type}\nСрок: {period} мес.\nЦена: {price} руб.",
    "order_approved": "✅ Ваша заявка #{order_id} одобрена! Подписка активирована.",
    "order_rejected": "❌ Ваша заявка #{order_id} отклонена. Платёж не подтверждён, свяжитесь с поддержкой.",
    "account_credentials": "📧 Данные аккаунта:\nEmail: {email}\nПароль: {password}",
    "error": "❌ Произошла ошибка. Пожалуйста, начните заново с команды /start",
    "not_admin": "⛔ У вас нет прав администратора.",
    "service_added": "✅ Сервис добавлен.",
    "account_added": "✅ Аккаунт добавлен в базу данных.",
    "stats": "📊 Статистика:\nПользователей: {users_count}\nЗаказов: {orders_count}\nАктивных: {active_orders}\nАккаунтов доступно: {accounts_available}"
}

# Доступные сервисы (только Spotify и SoundCloud)
SERVICES = {
    "spotify": "Spotify Premium",
    "soundcloud": "SoundCloud Go+"
}

# ========== ОСНОВНОЙ КОД БОТА ==========
# Далее следует основной код, менять его не нужно, если не требуется изменение логики

import asyncio
import logging
import sqlite3
from typing import Optional

from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
router = Router()
dp.include_router(router)


# ========== СОСТОЯНИЯ FSM ==========
class OrderStates(StatesGroup):
    """Машина состояний для оформления заказа"""
    select_service = State()
    select_account_type = State()
    enter_email = State()
    enter_password = State()
    select_period = State()
    send_payment = State()


class AdminStates(StatesGroup):
    """Машина состояний для админ-действий"""
    add_service = State()
    add_account = State()
    add_account_email = State()
    add_account_password = State()


# ========== БАЗА ДАННЫХ ==========
class Database:
    """Класс для работы с базой данных SQLite"""

    def __init__(self, db_path: str = "subscription_bot.db"):
        self.db_path = db_path
        self.init_db()

    def get_connection(self):
        """Получить соединение с БД"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        """Инициализация таблиц в базе данных"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Таблица пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER UNIQUE NOT NULL,
                    username TEXT,
                    full_name TEXT,
                    is_admin BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Таблица сервисов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS services (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    is_active BOOLEAN DEFAULT 1
                )
            ''')

            # Таблица заказов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    service_id INTEGER NOT NULL,
                    account_type TEXT NOT NULL,
                    period INTEGER NOT NULL,
                    price INTEGER NOT NULL,
                    email TEXT,
                    password TEXT,
                    screenshot_file_id TEXT,
                    status TEXT DEFAULT 'pending',
                    admin_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id),
                    FOREIGN KEY (service_id) REFERENCES services (id)
                )
            ''')

            # Таблица аккаунтов для новых подписок
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    service_id INTEGER NOT NULL,
                    email TEXT NOT NULL,
                    password TEXT NOT NULL,
                    is_used BOOLEAN DEFAULT 0,
                    order_id INTEGER,
                    used_at TIMESTAMP,
                    FOREIGN KEY (service_id) REFERENCES services (id),
                    FOREIGN KEY (order_id) REFERENCES orders (id)
                )
            ''')

            # Таблица логов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    action TEXT NOT NULL,
                    details TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Вставляем базовые сервисы если их нет
            for service_id, display_name in SERVICES.items():
                cursor.execute(
                    "INSERT OR IGNORE INTO services (name, display_name) VALUES (?, ?)",
                    (service_id, display_name)
                )

            conn.commit()

    def add_user(self, user_id: int, username: str, full_name: str):
        """Добавить пользователя в БД"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR IGNORE INTO users (user_id, username, full_name, is_admin) VALUES (?, ?, ?, ?)",
                (user_id, username, full_name, 1 if user_id in ADMIN_IDS else 0)
            )
            conn.commit()

    def get_service_id(self, service_name: str) -> Optional[int]:
        """Получить ID сервиса по имени"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM services WHERE name = ?", (service_name,))
            result = cursor.fetchone()
            return result['id'] if result else None

    def get_service_name(self, service_id: int) -> Optional[str]:
        """Получить имя сервиса по ID"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT display_name FROM services WHERE id = ?", (service_id,))
            result = cursor.fetchone()
            return result['display_name'] if result else None

    def create_order(self, user_id: int, service_id: int, account_type: str,
                     period: int, price: int, email: str = None, password: str = None) -> int:
        """Создать новый заказ"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO orders 
                (user_id, service_id, account_type, period, price, email, password, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')
            ''', (user_id, service_id, account_type, period, price, email, password))
            order_id = cursor.lastrowid
            conn.commit()

            # Логирование
            self.log_action(user_id, f"create_order", f"order_id={order_id}")

            return order_id

    def update_order_screenshot(self, order_id: int, file_id: str):
        """Обновить скриншот оплаты в заказе"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE orders SET screenshot_file_id = ? WHERE id = ?",
                (file_id, order_id)
            )
            conn.commit()

    def update_order_status(self, order_id: int, status: str, admin_id: int = None):
        """Обновить статус заказа"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE orders SET status = ?, admin_id = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (status, admin_id, order_id)
            )
            conn.commit()

    def get_order(self, order_id: int):
        """Получить информацию о заказе"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT o.*, u.username, s.display_name as service_name
                FROM orders o
                JOIN users u ON o.user_id = u.user_id
                JOIN services s ON o.service_id = s.id
                WHERE o.id = ?
            ''', (order_id,))
            return cursor.fetchone()

    def get_pending_orders(self):
        """Получить все ожидающие заказы"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT o.*, u.username, s.display_name as service_name
                FROM orders o
                JOIN users u ON o.user_id = u.user_id
                JOIN services s ON o.service_id = s.id
                WHERE o.status = 'pending'
                ORDER BY o.created_at DESC
            ''')
            return cursor.fetchall()

    def get_available_account(self, service_id: int):
        """Получить доступный аккаунт для сервиса"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM accounts 
                WHERE service_id = ? AND is_used = 0 
                LIMIT 1
            ''', (service_id,))
            return cursor.fetchone()

    def mark_account_used(self, account_id: int, order_id: int):
        """Пометить аккаунт как использованный"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE accounts 
                SET is_used = 1, order_id = ?, used_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (order_id, account_id))
            conn.commit()

    def add_account(self, service_id: int, email: str, password: str):
        """Добавить новый аккаунт в базу"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO accounts (service_id, email, password)
                VALUES (?, ?, ?)
            ''', (service_id, email, password))
            conn.commit()

    def add_service(self, name: str, display_name: str):
        """Добавить новый сервис"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO services (name, display_name)
                VALUES (?, ?)
            ''', (name, display_name))
            conn.commit()

    def get_stats(self):
        """Получить статистику"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) as count FROM users")
            users_count = cursor.fetchone()['count']

            cursor.execute("SELECT COUNT(*) as count FROM orders")
            orders_count = cursor.fetchone()['count']

            cursor.execute("SELECT COUNT(*) as count FROM orders WHERE status = 'approved'")
            active_orders = cursor.fetchone()['count']

            cursor.execute("SELECT COUNT(*) as count FROM accounts WHERE is_used = 0")
            accounts_available = cursor.fetchone()['count']

            return {
                'users_count': users_count,
                'orders_count': orders_count,
                'active_orders': active_orders,
                'accounts_available': accounts_available
            }

    def log_action(self, user_id: int, action: str, details: str = None):
        """Логировать действие"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO logs (user_id, action, details) VALUES (?, ?, ?)",
                (user_id, action, details)
            )
            conn.commit()


# Инициализация базы данных
db = Database()


# ========== ХЕЛПЕР-ФУНКЦИИ ==========
def is_admin(user_id: int) -> bool:
    """Проверить, является ли пользователь администратором"""
    return user_id in ADMIN_IDS


def get_services_keyboard():
    """Клавиатура для выбора сервиса"""
    builder = InlineKeyboardBuilder()

    # Получаем активные сервисы из БД
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name, display_name FROM services WHERE is_active = 1")
        services = cursor.fetchall()

    for service in services:
        builder.button(text=service['display_name'], callback_data=f"service_{service['name']}")

    builder.adjust(2)
    return builder.as_markup()


def get_account_type_keyboard():
    """Клавиатура для выбора типа аккаунта"""
    buttons = [
        [InlineKeyboardButton(text="👤 Личный аккаунт", callback_data="account_personal")],
        [InlineKeyboardButton(text="🆕 Новый аккаунт", callback_data="account_new")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_period_keyboard(service: str):
    """Клавиатура для выбора срока подписки"""
    builder = InlineKeyboardBuilder()

    prices = PRICES.get(service, {})
    for period, price in prices.items():
        builder.button(
            text=f"{period} мес. - {price} руб.",
            callback_data=f"period_{period}"
        )

    builder.adjust(2)
    return builder.as_markup()


def get_admin_actions_keyboard():
    """Клавиатура для админ-действий"""
    buttons = [
        [InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="➕ Добавить сервис", callback_data="admin_add_service")],
        [InlineKeyboardButton(text="👥 Добавить аккаунт", callback_data="admin_add_account")],
        [InlineKeyboardButton(text="📋 Ожидающие заказы", callback_data="admin_pending_orders")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_order_action_keyboard(order_id: int):
    """Клавиатура для действий с заказом (админ)"""
    buttons = [
        [
            InlineKeyboardButton(text="✅ Одобрить", callback_data=f"approve_{order_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{order_id}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ========== ОБРАБОТЧИКИ КОМАНД ==========
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    username = message.from_user.username
    full_name = message.from_user.full_name

    # Добавляем пользователя в БД
    db.add_user(user_id, username, full_name)

    # Логирование
    db.log_action(user_id, "start_command")

    # Сброс состояния
    await state.clear()

    # Приветствие для админа
    if is_admin(user_id):
        await message.answer(
            "👋 Добро пожаловать, администратор!",
            reply_markup=get_admin_actions_keyboard()
        )
        return

    # Приветствие для обычного пользователя
    await message.answer(
        TEXTS['start'],
        reply_markup=get_services_keyboard()
    )
    await state.set_state(OrderStates.select_service)


@router.message(Command("admin"))
async def cmd_admin(message: Message):
    """Команда для админ-панели"""
    user_id = message.from_user.id

    if not is_admin(user_id):
        await message.answer(TEXTS['not_admin'])
        return

    db.log_action(user_id, "admin_panel")
    await message.answer(
        "⚙️ Панель администратора",
        reply_markup=get_admin_actions_keyboard()
    )


# ========== ОБРАБОТЧИКИ ПОЛЬЗОВАТЕЛЯ ==========
@router.callback_query(F.data.startswith("service_"))
async def process_service_selection(callback: CallbackQuery, state: FSMContext):
    """Обработка выбора сервиса"""
    service = callback.data.split("_")[1]

    await state.update_data(service=service)

    await callback.message.edit_text(
        TEXTS['select_account_type'],
        reply_markup=get_account_type_keyboard()
    )
    await state.set_state(OrderStates.select_account_type)

    db.log_action(callback.from_user.id, "select_service", f"service={service}")


@router.callback_query(F.data == "account_personal")
async def process_personal_account(callback: CallbackQuery, state: FSMContext):
    """Выбран личный аккаунт"""
    await state.update_data(account_type="personal")

    await callback.message.edit_text(TEXTS['enter_email'])
    await state.set_state(OrderStates.enter_email)

    db.log_action(callback.from_user.id, "select_account_type", "type=personal")


@router.callback_query(F.data == "account_new")
async def process_new_account(callback: CallbackQuery, state: FSMContext):
    """Выбран новый аккаунт"""
    await state.update_data(account_type="new")

    data = await state.get_data()
    service = data.get('service')

    await callback.message.edit_text(
        TEXTS['select_period'],
        reply_markup=get_period_keyboard(service)
    )
    await state.set_state(OrderStates.select_period)

    db.log_action(callback.from_user.id, "select_account_type", "type=new")


@router.message(OrderStates.enter_email)
async def process_email(message: Message, state: FSMContext):
    """Обработка email"""
    email = message.text.strip()

    # Простая валидация email
    if "@" not in email or "." not in email:
        await message.answer("❌ Пожалуйста, введите корректный email:")
        return

    await state.update_data(email=email)

    await message.answer(TEXTS['enter_password'])
    await state.set_state(OrderStates.enter_password)


@router.message(OrderStates.enter_password)
async def process_password(message: Message, state: FSMContext):
    """Обработка пароля"""
    password = message.text.strip()

    if len(password) < 4:
        await message.answer("❌ Пароль слишком короткий. Введите пароль:")
        return

    await state.update_data(password=password)

    data = await state.get_data()
    service = data.get('service')

    await message.answer(
        TEXTS['select_period'],
        reply_markup=get_period_keyboard(service)
    )
    await state.set_state(OrderStates.select_period)


@router.callback_query(F.data.startswith("period_"))
async def process_period_selection(callback: CallbackQuery, state: FSMContext):
    """Обработка выбора периода"""
    period = callback.data.split("_")[1]
    data = await state.get_data()
    service = data.get('service')

    # Получаем цену из конфига
    price = PRICES.get(service, {}).get(period, 0)

    if price == 0:
        await callback.answer("❌ Ошибка при получении цены")
        return

    await state.update_data(period=period, price=price)

    await callback.message.edit_text(
        TEXTS['send_payment'].format(price=price, user_id=callback.from_user.id)
    )
    await state.set_state(OrderStates.send_payment)

    db.log_action(callback.from_user.id, "select_period", f"period={period}, price={price}")


@router.message(OrderStates.send_payment, F.photo)
async def process_payment_screenshot(message: Message, state: FSMContext):
    """Обработка скриншота оплаты"""
    data = await state.get_data()

    # Получаем ID сервиса из БД
    service_id = db.get_service_id(data['service'])
    if not service_id:
        await message.answer(TEXTS['error'])
        await state.clear()
        return

    # Создаем заказ
    order_id = db.create_order(
        user_id=message.from_user.id,
        service_id=service_id,
        account_type=data['account_type'],
        period=int(data['period']),
        price=data['price'],
        email=data.get('email'),
        password=data.get('password')
    )

    # Сохраняем file_id скриншота
    file_id = message.photo[-1].file_id
    db.update_order_screenshot(order_id, file_id)

    # Отправляем уведомление пользователю
    await message.answer(TEXTS['payment_received'])
    await message.answer(TEXTS['order_created'].format(order_id=order_id))

    # Отправляем уведомление админам
    order = db.get_order(order_id)

    # Формируем текст уведомления
    if data['account_type'] == 'personal':
        text = TEXTS['admin_notification'].format(
            order_id=order_id,
            username=order['username'] or "Нет username",
            user_id=message.from_user.id,
            service=order['service_name'],
            account_type="Личный",
            period=data['period'],
            price=data['price'],
            email=data.get('email', 'Не указан'),
            password=data.get('password', 'Не указан')
        )
    else:
        text = TEXTS['admin_notification_new'].format(
            order_id=order_id,
            username=order['username'] or "Нет username",
            user_id=message.from_user.id,
            service=order['service_name'],
            account_type="Новый",
            period=data['period'],
            price=data['price']
        )

    # Отправляем всем админам
    for admin_id in ADMIN_IDS:
        try:
            # Отправляем текст с кнопками
            await bot.send_message(
                admin_id,
                text,
                reply_markup=get_order_action_keyboard(order_id)
            )

            # Отправляем скриншот отдельно
            await bot.send_photo(admin_id, file_id)
        except Exception as e:
            logger.error(f"Ошибка отправки админу {admin_id}: {e}")

    db.log_action(message.from_user.id, "payment_sent", f"order_id={order_id}")
    await state.clear()


# ========== ОБРАБОТЧИКИ АДМИНИСТРАТОРА ==========
@router.callback_query(F.data == "admin_stats")
async def admin_stats(callback: CallbackQuery):
    """Показать статистику"""
    if not is_admin(callback.from_user.id):
        await callback.answer(TEXTS['not_admin'])
        return

    stats = db.get_stats()
    text = TEXTS['stats'].format(**stats)

    await callback.message.edit_text(text)
    db.log_action(callback.from_user.id, "view_stats")


@router.callback_query(F.data == "admin_add_service")
async def admin_add_service_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления сервиса"""
    if not is_admin(callback.from_user.id):
        await callback.answer(TEXTS['not_admin'])
        return

    await callback.message.edit_text(
        "Введите название сервиса (латинскими буквами, без пробелов):\nНапример: apple_music"
    )
    await state.set_state(AdminStates.add_service)


@router.message(AdminStates.add_service)
async def admin_add_service_finish(message: Message, state: FSMContext):
    """Завершение добавления сервиса"""
    service_name = message.text.strip().lower()

    await message.answer("Введите отображаемое название сервиса:\nНапример: Apple Music")
    await state.update_data(service_name=service_name)
    await state.set_state(AdminStates.add_account)  # Переиспользуем состояние


@router.message(F.text, AdminStates.add_account)  # Здесь это состояние для отображаемого имени
async def admin_add_service_display_name(message: Message, state: FSMContext):
    """Добавление отображаемого имени сервиса"""
    data = await state.get_data()
    service_name = data.get('service_name')
    display_name = message.text.strip()

    # Добавляем сервис в БД
    db.add_service(service_name, display_name)

    await message.answer(TEXTS['service_added'])
    db.log_action(message.from_user.id, "add_service", f"service={service_name}")
    await state.clear()


@router.callback_query(F.data == "admin_add_account")
async def admin_add_account_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления аккаунта"""
    if not is_admin(callback.from_user.id):
        await callback.answer(TEXTS['not_admin'])
        return

    # Показываем список сервисов для выбора
    builder = InlineKeyboardBuilder()

    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, display_name FROM services WHERE is_active = 1")
        services = cursor.fetchall()

    for service in services:
        builder.button(text=service['display_name'], callback_data=f"add_acc_{service['id']}")

    builder.adjust(2)

    await callback.message.edit_text(
        "Выберите сервис для добавления аккаунта:",
        reply_markup=builder.as_markup()
    )


@router.callback_query(F.data.startswith("add_acc_"))
async def admin_add_account_service(callback: CallbackQuery, state: FSMContext):
    """Выбор сервиса для добавления аккаунта"""
    service_id = int(callback.data.split("_")[2])

    await state.update_data(service_id=service_id)
    await callback.message.edit_text("Введите email аккаунта:")
    await state.set_state(AdminStates.add_account_email)


@router.message(AdminStates.add_account_email)
async def admin_add_account_email(message: Message, state: FSMContext):
    """Ввод email для нового аккаунта"""
    email = message.text.strip()

    await state.update_data(email=email)
    await message.answer("Введите пароль аккаунта:")
    await state.set_state(AdminStates.add_account_password)


@router.message(AdminStates.add_account_password)
async def admin_add_account_password(message: Message, state: FSMContext):
    """Ввод пароля для нового аккаунта"""
    password = message.text.strip()
    data = await state.get_data()

    # Добавляем аккаунт в БД
    db.add_account(data['service_id'], data['email'], password)

    await message.answer(TEXTS['account_added'])
    db.log_action(message.from_user.id, "add_account", f"service_id={data['service_id']}")
    await state.clear()


@router.callback_query(F.data == "admin_pending_orders")
async def admin_pending_orders(callback: CallbackQuery):
    """Показать ожидающие заказы"""
    if not is_admin(callback.from_user.id):
        await callback.answer(TEXTS['not_admin'])
        return

    orders = db.get_pending_orders()

    if not orders:
        await callback.message.edit_text("📭 Нет ожидающих заказов.")
        return

    text = "📋 Ожидающие заказы:\n\n"
    for order in orders:
        text += f"#{order['id']} - {order['service_name']} - {order['account_type']} - {order['period']} мес.\n"

    await callback.message.edit_text(text)
    db.log_action(callback.from_user.id, "view_pending_orders")


@router.callback_query(F.data.startswith("approve_"))
async def approve_order(callback: CallbackQuery):
    """Одобрить заказ"""
    if not is_admin(callback.from_user.id):
        await callback.answer(TEXTS['not_admin'])
        return

    order_id = int(callback.data.split("_")[1])
    order = db.get_order(order_id)

    if not order:
        await callback.answer("❌ Заказ не найден")
        return

    # Обновляем статус заказа
    db.update_order_status(order_id, "approved", callback.from_user.id)

    # Если это новый аккаунт, находим доступный аккаунт и отправляем пользователю
    if order['account_type'] == 'new':
        account = db.get_available_account(order['service_id'])

        if account:
            # Помечаем аккаунт как использованный
            db.mark_account_used(account['id'], order_id)

            # Отправляем данные пользователю
            try:
                await bot.send_message(
                    order['user_id'],
                    TEXTS['order_approved'].format(order_id=order_id)
                )
                await bot.send_message(
                    order['user_id'],
                    TEXTS['account_credentials'].format(
                        email=account['email'],
                        password=account['password']
                    )
                )
            except Exception as e:
                logger.error(f"Ошибка отправки пользователю: {e}")
        else:
            # Нет доступных аккаунтов
            await bot.send_message(
                order['user_id'],
                "✅ Заявка одобрена, но аккаунты закончились. Свяжитесь с поддержкой."
            )
    else:
        # Для личного аккаунта просто отправляем подтверждение
        try:
            await bot.send_message(
                order['user_id'],
                TEXTS['order_approved'].format(order_id=order_id)
            )
        except Exception as e:
            logger.error(f"Ошибка отправки пользователю: {e}")

    # Уведомляем админа
    await callback.message.edit_text(f"✅ Заказ #{order_id} одобрен.")

    db.log_action(callback.from_user.id, "approve_order", f"order_id={order_id}")


@router.callback_query(F.data.startswith("reject_"))
async def reject_order(callback: CallbackQuery):
    """Отклонить заказ"""
    if not is_admin(callback.from_user.id):
        await callback.answer(TEXTS['not_admin'])
        return

    order_id = int(callback.data.split("_")[1])
    order = db.get_order(order_id)

    if not order:
        await callback.answer("❌ Заказ не найден")
        return

    # Обновляем статус заказа
    db.update_order_status(order_id, "rejected", callback.from_user.id)

    # Уведомляем пользователя
    try:
        await bot.send_message(
            order['user_id'],
            TEXTS['order_rejected'].format(order_id=order_id)
        )
    except Exception as e:
        logger.error(f"Ошибка отправки пользователю: {e}")

    # Уведомляем админа
    await callback.message.edit_text(f"❌ Заказ #{order_id} отклонен.")

    db.log_action(callback.from_user.id, "reject_order", f"order_id={order_id}")


# ========== ЗАПУСК БОТА ==========
async def main():
    """Основная функция запуска бота"""
    logger.info("Бот запускается...")

    # Удаляем вебхук (на всякий случай)
    await bot.delete_webhook(drop_pending_updates=True)

    # Запускаем поллинг
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
