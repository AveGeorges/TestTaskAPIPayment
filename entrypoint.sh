#!/bin/sh
set -e

export POSTGRES_HOST="${POSTGRES_HOST:-db}"
export POSTGRES_PORT="${POSTGRES_PORT:-5432}"
export POSTGRES_DB="${POSTGRES_DB:-payments}"
export POSTGRES_USER="${POSTGRES_USER:-payments}"
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-payments}"

python manage.py migrate --noinput
python manage.py seed_demo_orders

exec gunicorn core.wsgi:application --bind 0.0.0.0:8000

