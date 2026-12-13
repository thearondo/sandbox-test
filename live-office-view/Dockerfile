# Static, read-only prototype. Serves only the app files (no PROMPT.md, no Dockerfile, no nginx.conf).
# Official nginx 1.30.9, user 101, listen 8080. No env vars, no secrets, no build step.
FROM nginx:1.30.9-alpine@sha256:f4d899d80aace5e118306956588eb256be0a1bcac97058d98e4788cd1c9082d5

USER root
# The stock master config is for root. Drop the user directive, keep the pid and
# temp files under /tmp, and log to the console so a read-only root can start.
RUN rm -f /etc/nginx/conf.d/default.conf /usr/share/nginx/html/50x.html \
 && printf '%s\n' \
    'worker_processes auto;' \
    'error_log /dev/stderr notice;' \
    'pid /tmp/nginx.pid;' \
    '' \
    'events {' \
    '    worker_connections 1024;' \
    '}' \
    '' \
    'http {' \
    '    include /etc/nginx/mime.types;' \
    '    default_type application/octet-stream;' \
    '    access_log /dev/stdout;' \
    '    sendfile on;' \
    '    keepalive_timeout 65;' \
    '    client_body_temp_path /tmp/client_temp;' \
    '    proxy_temp_path /tmp/proxy_temp;' \
    '    fastcgi_temp_path /tmp/fastcgi_temp;' \
    '    uwsgi_temp_path /tmp/uwsgi_temp;' \
    '    scgi_temp_path /tmp/scgi_temp;' \
    '    include /etc/nginx/conf.d/*.conf;' \
    '}' \
    > /etc/nginx/nginx.conf \
 && mkdir -p /tmp/client_temp /tmp/proxy_temp /tmp/fastcgi_temp /tmp/uwsgi_temp /tmp/scgi_temp \
 && chown 101:101 /tmp/client_temp /tmp/proxy_temp /tmp/fastcgi_temp /tmp/uwsgi_temp /tmp/scgi_temp

COPY nginx.conf /etc/nginx/conf.d/live-office-view.conf
COPY index.html /usr/share/nginx/html/index.html
COPY css/ /usr/share/nginx/html/css/
COPY js/ /usr/share/nginx/html/js/
COPY data/ /usr/share/nginx/html/data/

USER 101
EXPOSE 8080
ENTRYPOINT ["/bin/sh", "-c"]
CMD ["mkdir -p /tmp/client_temp /tmp/proxy_temp /tmp/fastcgi_temp /tmp/uwsgi_temp /tmp/scgi_temp && exec nginx -g 'daemon off;'"]
