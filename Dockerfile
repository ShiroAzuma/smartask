FROM python:3.11-slim

WORKDIR /app

# Зависимости системы (для dateparser)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Том для хранения базы данных между перезапусками
VOLUME ["/app/data"]
ENV DB_PATH=/app/data/tasks.db

CMD ["python", "bot.py"]
