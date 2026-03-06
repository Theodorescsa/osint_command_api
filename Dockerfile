# Sử dụng Python image nhẹ và ổn định
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Thêm "adb" vào danh sách cài đặt của apt-get
RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    adb \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . /app/

RUN python manage.py collectstatic --noinput

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "osint_command_api.wsgi:application"]