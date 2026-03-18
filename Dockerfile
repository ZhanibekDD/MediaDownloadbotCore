FROM python:3.13-slim

WORKDIR /app

# Зависимости: ffmpeg, curl, unzip (нужен для Deno)
RUN apt-get update --fix-missing \
    && apt-get install -y --no-install-recommends --fix-missing \
        curl \
        unzip \
        ffmpeg \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Установка uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:${PATH}"

# Установка Deno (нужен yt-dlp для расшифровки JS-токенов YouTube)
RUN curl -fsSL https://deno.land/install.sh | sh
ENV DENO_INSTALL="/root/.deno"
ENV PATH="${DENO_INSTALL}/bin:${PATH}"

# Копируем файлы зависимостей
COPY pyproject.toml uv.lock ./

# Устанавливаем зависимости проекта
RUN uv sync --frozen

# Обновляем yt-dlp (для НЕ-YouTube сервисов: TikTok, Reddit, Rutube и т.д.)
RUN uv pip install --upgrade "yt-dlp[default]"

# Создаем директории
RUN mkdir -p /app/src/storage /app/src/storage/downloads

# Копируем проект (включая tests)
COPY . .

CMD ["uv", "run", "main.py"]
