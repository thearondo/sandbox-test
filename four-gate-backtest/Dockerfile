# Read-only results page. Serves the pre-built static site/ folder only.
# Pinned index digest sha256:f4d899d80aace5e118306956588eb256be0a1bcac97058d98e4788cd1c9082d5 is nginx:1.30.9-alpine.
FROM nginx:1.30.9-alpine@sha256:f4d899d80aace5e118306956588eb256be0a1bcac97058d98e4788cd1c9082d5

USER root
RUN apk upgrade --no-cache busybox busybox-binsh ssl_client zlib

COPY deploy/nginx.conf /etc/nginx/nginx.conf
COPY deploy/entrypoint.sh /entrypoint.sh
COPY site/ /usr/share/nginx/html/
COPY results/results.json /usr/share/nginx/html/results.json
COPY results/paper_options_log.csv /usr/share/nginx/html/paper_options_log.csv

RUN rm -f /usr/share/nginx/html/50x.html /etc/nginx/conf.d/default.conf \
    && chmod 755 /entrypoint.sh \
    && chmod -R a+rX /usr/share/nginx/html

USER 101
EXPOSE 8080
ENTRYPOINT ["/entrypoint.sh"]
HEALTHCHECK CMD wget -qO- http://127.0.0.1:8080/ >/dev/null || exit 1
