FROM python:3.9-slim
#FROM mirror.gcr.io/library/python:3.12-slim

WORKDIR /app

# Копируем зависимости и устанавливаем их
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код приложения
COPY app.py .

# Создаем пользователя для безопасности
RUN useradd -m -u 1000 appuser
RUN chown -R appuser:appuser /app
USER appuser

# Переменные окружения
ENV PYTHONUNBUFFERED=1
ENV PORT=8000
ENV HOST=0.0.0.0

# Открываем порт
EXPOSE 8000

# Запускаем приложение
CMD ["python", "app.py"]
