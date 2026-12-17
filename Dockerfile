FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Asia/Tehran \
    DATA_DIR=/data

# procps → pkill/pgrep (مدیریت پردازش سلف‌ها) | tini → جمع‌کردن پردازش‌های zombie
RUN apt-get update \
    && apt-get install -y --no-install-recommends procps tini tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN mkdir -p /data

ENTRYPOINT ["tini", "--"]
CMD ["python", "start.py"]
