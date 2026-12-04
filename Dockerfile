# One image for both React & Django 

# --- Stage 1: React App ---
FROM node:22-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Stage 2: Django + Gunicorn ---
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FRONTEND_DIST=/app/frontend/dist

WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend /app/frontend/dist /app/frontend/dist

# Pre-compress the built app (WhiteNoise serves the .gz files directly) and collect
# Django's own static files. The secret key here is only for running these commands.
RUN python -m whitenoise.compress /app/frontend/dist \
    && DJANGO_SECRET_KEY=build-only python manage.py collectstatic --noinput

RUN useradd --create-home app
USER app

EXPOSE 8000
# One worker with threads: requests mostly wait on HERE/Open-Meteo, and a single process
# keeps one in-memory cache, so the heatmap reuses the forecasts the plan just fetched.
CMD gunicorn config.wsgi:application \
    --bind 0.0.0.0:${PORT:-8000} \
    --workers 1 --threads 8 \
    --timeout 120 \
    --access-logfile -
