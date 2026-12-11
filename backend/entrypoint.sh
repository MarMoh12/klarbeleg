#!/bin/sh
# Startet je nach Argument die Webanwendung oder die Hintergrundaufgaben.
set -e

case "$1" in
  web)
    python manage.py migrate --noinput
    python manage.py createcachetable
    exec gunicorn config.wsgi --bind 0.0.0.0:8000 --workers "${WEB_WORKERS:-3}" --access-logfile - --no-control-socket
    ;;
  worker)
    exec python manage.py procrastinate worker
    ;;
  *)
    exec "$@"
    ;;
esac
