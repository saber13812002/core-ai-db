#!/bin/sh
set -e
cd /var/www/html

if [ -z "${APP_KEY:-}" ]; then
    echo "[entrypoint] APP_KEY not set — generating one"
    php artisan key:generate --force
fi

echo "[entrypoint] waiting for PostgreSQL and running migrations (staging)..."
i=0
until php artisan migrate --force; do
    i=$((i + 1))
    if [ "$i" -ge 90 ]; then
        echo "[entrypoint] database not reachable after 180s, giving up"
        exit 1
    fi
    sleep 2
done

echo "[entrypoint] seeding reference data (idempotent)..."
# --class: skip DatabaseSeeder's User::factory() call, which needs fakerphp/faker
# (a dev-only dependency excluded from this production image).
php artisan db:seed --class=ReferenceDataSeeder --force

if [ "${ROLE:-web}" = "worker" ]; then
    echo "[entrypoint] starting queue worker"
    exec php artisan queue:work redis --tries=3 --backoff=5
fi

echo "[entrypoint] starting nginx + php-fpm"
php-fpm -D
exec nginx -g 'daemon off;'
