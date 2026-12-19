# PHP REST API gateway (Apache + PHP 8.4) in front of the Flask ML service
FROM php:8.4-apache

# Serve only public/ and route every request through public/index.php
ENV APACHE_DOCUMENT_ROOT=/var/www/html/public
RUN a2enmod rewrite \
    && sed -ri 's!/var/www/html!${APACHE_DOCUMENT_ROOT}!g' /etc/apache2/sites-available/*.conf \
    && sed -ri 's!/var/www/!${APACHE_DOCUMENT_ROOT}/!g' /etc/apache2/apache2.conf /etc/apache2/conf-available/*.conf \
    && printf '<Directory ${APACHE_DOCUMENT_ROOT}>\n    AllowOverride None\n    FallbackResource /index.php\n</Directory>\n' \
       > /etc/apache2/conf-available/api.conf \
    && a2enconf api \
    && echo 'ServerName localhost' >> /etc/apache2/apache2.conf \
    # Make Apache pass environment variables (ML_SERVICE_URL, DB_PATH, CORS_ORIGINS) to PHP
    && echo 'variables_order = "EGPCS"' > /usr/local/etc/php/conf.d/env.ini \
    && cp /usr/local/etc/php/php.ini-production /usr/local/etc/php/php.ini

WORKDIR /var/www/html
COPY public/ public/
COPY src/ src/

# SQLite database lives in a volume so prediction history survives restarts
RUN mkdir -p /var/www/html/data && chown -R www-data:www-data /var/www/html/data
VOLUME ["/var/www/html/data"]

ENV ML_SERVICE_URL=http://backend:5000 \
    DB_PATH=/var/www/html/data/predictions.sqlite
EXPOSE 80

HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=5 \
    CMD php -r 'exit(@file_get_contents("http://127.0.0.1/api/hello") === false ? 1 : 0);'
