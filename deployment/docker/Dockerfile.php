FROM php:8.2-apache
RUN apt-get update && apt-get install -y libpq-dev libredis-dev zip unzip && \
    docker-php-ext-install pdo pdo_pgsql && \
    pecl install redis && docker-php-ext-enable redis
COPY --from=composer:2 /usr/bin/composer /usr/bin/composer
WORKDIR /var/www/html
COPY backend/php-cms/composer.json backend/php-cms/composer.lock ./
RUN composer install --no-dev --optimize-autoloader
COPY backend/php-cms .
RUN chown -R www-data:www-data /var/www/html
EXPOSE 80
