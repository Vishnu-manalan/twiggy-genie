FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m twiggy && chown twiggy /app
COPY scripts/ scripts/
USER twiggy
RUN python -m scripts.download_dataset
COPY backend/ backend/
COPY alembic/ alembic/
COPY alembic.ini .
COPY --from=web /web/dist frontend/dist
CMD ["python", "-m", "scripts.serve"]
