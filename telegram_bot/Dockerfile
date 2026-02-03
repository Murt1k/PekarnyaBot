# Используем официальный образ Python в качестве базового
FROM python:3.13.7-slim

# Копируем весь код приложения
COPY . /bot

# Устанавливаем рабочую директорию
WORKDIR /bot

# Копируем файл зависимостей и устанавливаем их
COPY requirements.txt /bot
RUN pip install --no-cache-dir -r requirements.txt  # Устанавливаем зависимости

CMD ["sh", "-c", "python bot.py"]
