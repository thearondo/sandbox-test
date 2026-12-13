# Read-only results page. Serves the pre-built static site/ folder only.
FROM nginx:1.27-alpine
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY site/ /usr/share/nginx/html/
COPY results/results.json /usr/share/nginx/html/results.json
COPY results/paper_options_log.csv /usr/share/nginx/html/paper_options_log.csv
EXPOSE 80
HEALTHCHECK CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
