FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt ./requirements.txt

RUN pip install --upgrade pip && \
    pip install -r requirements.txt && \
    pip install fastapi uvicorn httpx chromadb google-generativeai openai pydantic python-dotenv anthropic "psycopg[binary]>=3.2.0"

COPY packages/ai-engine ./packages/ai-engine
COPY packages/database ./packages/database

WORKDIR /app/packages/ai-engine

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "/app/packages/ai-engine"]
