import asyncio
import logging
from aiogram import F
from aiogram import Bot, Dispatcher, types
from aiogram.filters.command import Command
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from config_reader import config
from handlers import cmd_commands, admin_panel
from database import *

# Объект бота
bot = Bot(
    token=config.bot_token.get_secret_value(),
    default=DefaultBotProperties(
        parse_mode=ParseMode.HTML
    )
)
dp = Dispatcher()


# Запуск процесса поллинга новых апдейтов
async def main():
	# Логгирование
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
    )

    # Диспетчер
    dp = Dispatcher()

    # Регистрация роутеров
    dp.include_routers(
        cmd_commands.router,
        admin_panel.admin_router
    )

    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())