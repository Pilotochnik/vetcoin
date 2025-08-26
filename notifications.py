import os
import logging
from datetime import datetime
from typing import List, Dict, Optional
import asyncio
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

logger = logging.getLogger(__name__)

class NotificationManager:
    def __init__(self, bot_app: Application = None):
        self.bot_app = bot_app
        self.enabled = os.getenv('ENABLE_NOTIFICATIONS', 'true').lower() == 'true'
        
    async def send_notification(self, telegram_id: str, message: str, keyboard: Optional[List[List[InlineKeyboardButton]]] = None) -> bool:
        """Отправка уведомления пользователю"""
        if not self.enabled or not self.bot_app:
            logger.info(f"Уведомления отключены или бот не инициализирован")
            return False
            
        try:
            if keyboard:
                reply_markup = InlineKeyboardMarkup(keyboard)
                await self.bot_app.bot.send_message(
                    chat_id=telegram_id,
                    text=message,
                    reply_markup=reply_markup,
                    parse_mode='HTML'
                )
            else:
                await self.bot_app.bot.send_message(
                    chat_id=telegram_id,
                    text=message,
                    parse_mode='HTML'
                )
            logger.info(f"Уведомление отправлено пользователю {telegram_id}")
            return True
        except Exception as e:
            logger.error(f"Ошибка отправки уведомления пользователю {telegram_id}: {e}")
            return False
    
    async def send_task_notification(self, telegram_id: str, task_title: str, status: str, admin_comment: str = None) -> bool:
        """Уведомление о статусе задания"""
        emoji_map = {
            'approved': '✅',
            'rejected': '❌',
            'pending': '⏳'
        }
        
        emoji = emoji_map.get(status, '📋')
        
        message = f"""
{emoji} <b>Обновление статуса задания</b>

📝 <b>Задание:</b> {task_title}
📊 <b>Статус:</b> {self.get_status_text(status)}

"""
        
        if admin_comment:
            message += f"💬 <b>Комментарий администратора:</b>\n{admin_comment}\n\n"
        
        if status == 'approved':
            message += "🎉 Поздравляем! Задание одобрено и веткоины начислены."
        elif status == 'rejected':
            message += "⚠️ Задание отклонено. Обратитесь к администратору за разъяснениями."
        else:
            message += "⏳ Задание отправлено на проверку администратору."
        
        return await self.send_notification(telegram_id, message)
    
    async def send_reward_notification(self, telegram_id: str, reward_title: str, vetcoins_spent: int, remaining_vetcoins: int) -> bool:
        """Уведомление об обмене награды"""
        message = f"""
🎁 <b>Награда получена!</b>

🏆 <b>Название:</b> {reward_title}
💰 <b>Потрачено веткоинов:</b> {vetcoins_spent}
💎 <b>Остаток веткоинов:</b> {remaining_vetcoins}

🎉 Наслаждайтесь вашей наградой!
        """
        
        return await self.send_notification(telegram_id, message)
    
    async def send_vetcoins_notification(self, telegram_id: str, amount: int, reason: str, total_vetcoins: int) -> bool:
        """Уведомление о начислении веткоинов"""
        message = f"""
💰 <b>Веткоины начислены!</b>

➕ <b>Количество:</b> +{amount} веткоинов
📝 <b>Причина:</b> {reason}
💎 <b>Общий баланс:</b> {total_vetcoins} веткоинов

🎯 Продолжайте в том же духе!
        """
        
        return await self.send_notification(telegram_id, message)
    
    async def send_system_notification(self, telegram_id: str, title: str, message_text: str, is_urgent: bool = False) -> bool:
        """Системное уведомление"""
        urgency_emoji = "🚨" if is_urgent else "ℹ️"
        
        message = f"""
{urgency_emoji} <b>{title}</b>

{message_text}

📅 {datetime.now().strftime('%d.%m.%Y %H:%M')}
        """
        
        return await self.send_notification(telegram_id, message)
    
    async def send_welcome_notification(self, telegram_id: str, username: str) -> bool:
        """Приветственное уведомление для нового пользователя"""
        message = f"""
🎉 <b>Добро пожаловать в систему Веткоин!</b>

👋 Привет, {username}!

🐾 Теперь вы являетесь частью команды ветеринарной клиники.

🎯 <b>Что делать дальше:</b>
• Просмотрите доступные задания
• Выполняйте задания для получения веткоинов
• Обменивайте веткоины на награды
• Следите за своим прогрессом

💡 <b>Совет:</b> Начните с простых заданий для накопления опыта.

Удачи в работе! 🚀
        """
        
        return await self.send_notification(telegram_id, message)
    
    async def send_reminder_notification(self, telegram_id: str, task_title: str, days_remaining: int) -> bool:
        """Напоминание о задании"""
        message = f"""
⏰ <b>Напоминание о задании</b>

📝 <b>Задание:</b> {task_title}
⏳ <b>Осталось дней:</b> {days_remaining}

⚠️ Не забудьте выполнить задание в срок!
        """
        
        return await self.send_notification(telegram_id, message)
    
    async def send_bulk_notification(self, telegram_ids: List[str], message: str, keyboard: Optional[List[List[InlineKeyboardButton]]] = None) -> Dict[str, bool]:
        """Массовая рассылка уведомлений"""
        results = {}
        
        for telegram_id in telegram_ids:
            success = await self.send_notification(telegram_id, message, keyboard)
            results[telegram_id] = success
            
            # Небольшая задержка между отправками
            await asyncio.sleep(0.1)
        
        return results
    
    def get_status_text(self, status: str) -> str:
        """Получение текста статуса на русском языке"""
        status_map = {
            'approved': 'Одобрено',
            'rejected': 'Отклонено',
            'pending': 'На рассмотрении'
        }
        return status_map.get(status, status)
    
    def set_bot_app(self, bot_app: Application):
        """Установка экземпляра бота для отправки уведомлений"""
        self.bot_app = bot_app
    
    def enable_notifications(self):
        """Включение уведомлений"""
        self.enabled = True
        logger.info("Уведомления включены")
    
    def disable_notifications(self):
        """Отключение уведомлений"""
        self.enabled = False
        logger.info("Уведомления отключены")

# Глобальный экземпляр менеджера уведомлений
notification_manager = NotificationManager()

def get_notification_manager() -> NotificationManager:
    """Получение глобального менеджера уведомлений"""
    return notification_manager
