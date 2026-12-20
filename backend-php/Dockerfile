# ---- Stage 1: install Composer dependencies (no dev packages) ----
FROM composer:2 AS vendor
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-dev --no-interaction --no-progress --prefer-dist --no-scripts --optimize-autoloader --ignore-platform-reqs
COPY src ./src
RUN composer dump-autoload --no-dev --optimize --classmap-authoritative

# ---- Stage 2: runtime PHP 8.4 + Apache ----
FROM php:8.4-apache
ENV APACHE_DOCUMENT_ROOT=/var/www/html/public \
    DB_DSN=sqlite:/var/www/data/app.sqlite
RUN a2enmod rewrite headers \
    && apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && mv "$PHP_INI_DIR/php.ini-production" "$PHP_INI_DIR/php.ini" \
    && echo "expose_php = Off" > "$PHP_INI_DIR/conf.d/zz-hardening.ini" \
    && mkdir -p /var/www/data && chown -R www-data:www-data /var/www/data
COPY docker/apache-vhost.conf /etc/apache2/sites-available/000-default.conf
WORKDIR /var/www/html
COPY --from=vendor /app/vendor ./vendor
COPY public ./public
COPY src ./src
VOLUME ["/var/www/data"]
EXPOSE 80
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD curl -fs "http://localhost/api/asteroids?limit=1" > /dev/null || exit 1
