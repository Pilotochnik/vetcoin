import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from dotenv import load_dotenv
import requests
import json
from notifications import get_notification_manager

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


class VetcoinBot:
    def __init__(self):
        self.token = os.getenv('TELEGRAM_BOT_TOKEN')
        self.webhook_url = os.getenv('WEBHOOK_URL', '')
        self.app = None

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        chat_id = update.effective_chat.id

        keyboard = [
            [InlineKeyboardButton("🔐 Авторизоваться в системе", callback_data="auth_request")],
            [InlineKeyboardButton("ℹ️ Информация о системе", callback_data="info")],
            [InlineKeyboardButton("📞 Поддержка", callback_data="support")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        welcome_text = f"""
🐾 Добро пожаловать в систему Веткоин, {user.first_name}!

Это система мотивации для сотрудников ветеринарной клиники.

🔑 Для доступа к системе необходимо авторизоваться.
📊 Вы сможете выполнять задания, зарабатывать веткоины и обменивать их на награды.

Нажмите кнопку "Авторизоваться в системе" для начала работы.
        """

        await update.message.reply_text(welcome_text, reply_markup=reply_markup)

        context.user_data['telegram_id'] = str(user.id)
        context.user_data['username'] = user.username or ''
        context.user_data['first_name'] = user.first_name or ''
        context.user_data['last_name'] = user.last_name or ''

    async def auth_request(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()

        user_data = context.user_data
        telegram_id = user_data.get('telegram_id')

        if not telegram_id:
            await query.edit_message_text("❌ Ошибка: не удалось получить данные пользователя")
            return

        auth_token = self.generate_auth_token(telegram_id)
        auth_url = f"{os.getenv('APP_URL', 'http://localhost:5000')}/telegram-auth?token={auth_token}"

        keyboard = [
            [InlineKeyboardButton("🌐 Открыть систему", url=auth_url)],
            [InlineKeyboardButton("🔄 Обновить статус", callback_data="check_auth")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        auth_text = f"""
🔐 Запрос на авторизацию

Ваши данные:
👤 ID: {telegram_id}
📝 Имя: {user_data.get('first_name', 'Не указано')}
📝 Фамилия: {user_data.get('last_name', 'Не указано')}
📝 Username: @{user_data.get('username', 'Не указан')}

Нажмите кнопку "Открыть систему" для завершения авторизации.
        """

        await query.edit_message_text(auth_text, reply_markup=reply_markup)
        context.user_data['auth_token'] = auth_token

    async def check_auth(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        await query.edit_message_text("✅ Авторизация успешно завершена! Теперь вы можете использовать систему Веткоин.")

    async def info(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()

        info_text = """
ℹ️ Система Веткоин

🐾 Это система мотивации для сотрудников ветеринарной клиники.

🎯 Основные возможности:
• Выполнение заданий и получение веткоинов
• Обмен веткоинов на награды
• Отслеживание прогресса
• Рейтинг сотрудников

💰 Веткоины можно получить за:
• Уборку и поддержание порядка
• Участие в сложных случаях
• Обучение новых сотрудников
• Идеи по улучшению работы
• И многое другое

🎁 Награды включают:
• Фирменный мерч
• Курсы повышения квалификации
• Дополнительные выходные
• И другие приятные бонусы
        """

        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(info_text, reply_markup=reply_markup)

    async def support(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()

        support_text = """
📞 Поддержка

Если у вас возникли вопросы или проблемы:

👨‍💼 Администратор системы
📧 Email: admin@vetcoin.local
📱 Telegram: @admin_support

🕒 Время работы: Пн-Пт 9:00-18:00

⚠️ В случае технических проблем:
1. Попробуйте обновить страницу
2. Очистите кэш браузера
3. Обратитесь к администратору
        """

        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="back_to_start")]]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(support_text, reply_markup=reply_markup)

    async def back_to_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()

        user = update.effective_user

        keyboard = [
            [InlineKeyboardButton("🔐 Авторизоваться в системе", callback_data="auth_request")],
            [InlineKeyboardButton("ℹ️ Информация о системе", callback_data="info")],
            [InlineKeyboardButton("📞 Поддержка", callback_data="support")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        welcome_text = f"""
🐾 Добро пожаловать в систему Веткоин, {user.first_name}!

Это система мотивации для сотрудников ветеринарной клиники.

🔑 Для доступа к системе необходимо авторизоваться.
📊 Вы сможете выполнять задания, зарабатывать веткоины и обменивать их на награды.

Нажмите кнопку "Авторизоваться в системе" для начала работы.
        """

        await query.edit_message_text(welcome_text, reply_markup=reply_markup)

    async def send_notification(self, user_id: str, message: str, keyboard=None):
        try:
            if keyboard:
                reply_markup = InlineKeyboardMarkup(keyboard)
                await self.app.bot.send_message(
                    chat_id=user_id,
                    text=message,
                    reply_markup=reply_markup
                )
            else:
                await self.app.bot.send_message(
                    chat_id=user_id,
                    text=message
                )
            return True
        except Exception as e:
            logger.error(f"Ошибка отправки уведомления пользователю {user_id}: {e}")
            return False

    def generate_auth_token(self, telegram_id: str) -> str:
        import hashlib
        import time
        token_data = f"{telegram_id}_{int(time.time())}"
        return hashlib.md5(token_data.encode()).hexdigest()

    def run(self):
        """Синхронный запуск бота (совместимо с PTB 22.x и Windows)."""
        if not self.token:
            logger.error("TELEGRAM_BOT_TOKEN не установлен")
            return

        self.app = Application.builder().token(self.token).build()

        self.app.add_handler(CommandHandler("start", self.start))
        self.app.add_handler(CallbackQueryHandler(self.auth_request, pattern="^auth_request$"))
        self.app.add_handler(CallbackQueryHandler(self.check_auth, pattern="^check_auth$"))
        self.app.add_handler(CallbackQueryHandler(self.info, pattern="^info$"))
        self.app.add_handler(CallbackQueryHandler(self.support, pattern="^support$"))
        self.app.add_handler(CallbackQueryHandler(self.back_to_start, pattern="^back_to_start$"))

        # Пробрасываем приложение в NotificationManager перед запуском
        try:
            notification_manager = get_notification_manager()
            notification_manager.set_bot_app(self.app)
        except Exception:
            pass

        # Для упрощения используем polling; при необходимости webhook настроить отдельно
        self.app.run_polling()
