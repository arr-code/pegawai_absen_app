FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Collect Django admin static files
RUN SECRET_KEY=build-only \
    ALLOWED_HOSTS=* \
    python manage.py collectstatic --noinput

# Session directory
RUN mkdir -p /app/django_sessions

EXPOSE 8000

CMD ["gunicorn", "pegawai_app.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "2", \
     "--timeout", "60", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
