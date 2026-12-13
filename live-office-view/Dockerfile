# Static, read-only prototype. Serves only the app files (no PROMPT.md, no Dockerfile, no nginx.conf).
# Coolify: Build Pack = Dockerfile, Base Directory = /live-office-view, port 80. No env vars, no secrets, no build step.
FROM nginx:1.27-alpine
RUN rm -f /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/live-office-view.conf
COPY index.html /usr/share/nginx/html/index.html
COPY css/ /usr/share/nginx/html/css/
COPY js/ /usr/share/nginx/html/js/
COPY data/ /usr/share/nginx/html/data/
EXPOSE 80
