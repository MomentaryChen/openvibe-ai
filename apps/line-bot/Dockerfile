FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN pip install --upgrade pip && \
    pip install fastapi uvicorn httpx line-bot-sdk "psycopg[binary]>=3.2.0"

COPY packages/database ./packages/database
COPY apps/line-bot ./apps/line-bot

WORKDIR /app/apps/line-bot

EXPOSE 8080

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
