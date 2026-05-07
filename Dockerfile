# Stage 1: Build Vite frontend
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

# Stage 2: Python backend
FROM python:3.12-slim
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY entrypoint.sh .
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

RUN chmod +x entrypoint.sh

RUN mkdir -p data/media/images data/media/videos data/media/audio data/media/final \
    data/clips data/logs

EXPOSE 8000
ENTRYPOINT ["./entrypoint.sh"]
