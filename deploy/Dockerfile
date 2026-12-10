# Core AI Factory — staging image (nginx + php-fpm, also used by the queue worker)
# Build context: repository root.
FROM php:8.4-fpm

# pdo_pgsql runtime driver + nginx for the web tier (one container runs both).
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl git unzip zip libpq-dev nginx \
    && docker-php-ext-install pdo_pgsql \
    && rm -rf /var/lib/apt/lists/* \
    && curl -sS https://getcomposer.org/installer -o /tmp/composer-setup.php \
    && php /tmp/composer-setup.php --install-dir=/usr/local/bin --filename=composer --quiet \
    && rm /tmp/composer-setup.php

WORKDIR /var/www/html

COPY . .

# Deterministic storage skeleton (the repo's storage contents are excluded from the build).
RUN mkdir -p storage/app/private storage/app/public \
             storage/framework/cache/data storage/framework/sessions \
             storage/framework/testing storage/framework/views \
             storage/logs

# Build-time .env: only so `artisan` can boot during image build (OpenAPI
# generation). Runtime values come from container env vars (see docker-compose.yml).
RUN printf 'APP_ENV=staging\nAPP_KEY=base64:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\nDB_CONNECTION=pgsql\nDB_HOST=db\nDB_DATABASE=core_ai_db_staging\nDB_USERNAME=core_ai\n' > .env \
    && composer install --no-dev --no-interaction --prefer-dist --optimize-autoloader \
    && php deploy/openapi/generate-openapi.php > public/openapi.json \
    && rm -f /etc/nginx/sites-enabled/default \
    && cp deploy/nginx/app.conf /etc/nginx/conf.d/default.conf \
    && cp deploy/entrypoint.sh /entrypoint.sh \
    && chmod +x /entrypoint.sh \
    && chown -R www-data:www-data storage bootstrap/cache public

EXPOSE 80 9000
ENTRYPOINT ["/entrypoint.sh"]
