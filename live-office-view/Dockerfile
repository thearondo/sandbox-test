# Static, read-only prototype. Serves only the app files (no PROMPT.md, no Dockerfile, no nginx.conf).
# Unprivileged nginx, listen 8080. No env vars, no secrets, no build step.
FROM nginxinc/nginx-unprivileged:stable-alpine@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03
USER root
RUN rm -f /etc/nginx/conf.d/default.conf /etc/nginx/templates/default.conf.template /usr/share/nginx/html/50x.html
COPY nginx.conf /etc/nginx/conf.d/live-office-view.conf
COPY index.html /usr/share/nginx/html/index.html
COPY css/ /usr/share/nginx/html/css/
COPY js/ /usr/share/nginx/html/js/
COPY data/ /usr/share/nginx/html/data/
USER nginx
EXPOSE 8080
