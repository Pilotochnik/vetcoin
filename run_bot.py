#!/usr/bin/env python3
"""
Скрипт для запуска телеграм бота Веткоин
"""

import logging
from telegram_bot import VetcoinBot
from notifications import get_notification_manager

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def main():
    """Основная функция запуска бота (синхронная)."""
    try:
        logger.info("Запуск телеграм бота Веткоин...")

        bot = VetcoinBot()

        # Связываем менеджер уведомлений с приложением Telegram будет выполнено внутри bot.run()
        logger.info("Бот успешно инициализирован")
        logger.info("Для остановки бота нажмите Ctrl+C")

        bot.run()

    except KeyboardInterrupt:
        logger.info("Получен сигнал остановки, завершаем работу бота...")
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
        raise

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nБот остановлен пользователем")
    except Exception as e:
        print(f"Критическая ошибка: {e}")
        exit(1)
