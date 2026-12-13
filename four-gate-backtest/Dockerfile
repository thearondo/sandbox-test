# Read-only results page. Serves the pre-built static site/ folder only.
# Registry check 2026-12-13: this index digest is library/nginx tag 1.30.9-alpine.
FROM nginx:1.30.9-alpine@sha256:f4d899d80aace5e118306956588eb256be0a1bcac97058d98e4788cd1c9082d5

COPY deploy/nginx.conf /etc/nginx/nginx.conf
COPY deploy/entrypoint.sh /entrypoint.sh
COPY site/ /usr/share/nginx/html/
COPY results/results.json /usr/share/nginx/html/results.json
COPY results/paper_options_log.csv /usr/share/nginx/html/paper_options_log.csv

USER root
# Served copy only. The repo file and its numbers stay as reviewed.
RUN sed -i 's#Fleet/outputs/dev/sandbox-apps/2026/ (Forge proposal; Anchor to confirm)#owner: project lead#' /usr/share/nginx/html/results.json \
    && rm -f /usr/share/nginx/html/50x.html /etc/nginx/conf.d/default.conf \
    && chmod 755 /entrypoint.sh \
    && chown -R 101:0 /usr/share/nginx/html \
    && chmod -R a+rX /usr/share/nginx/html

USER 101
EXPOSE 8080
ENTRYPOINT ["/entrypoint.sh"]
HEALTHCHECK CMD wget -qO- http://127.0.0.1:8080/ >/dev/null || exit 1
