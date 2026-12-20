# ---- Stage 1: build the Angular production bundle ----
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npx ng build --configuration production

# ---- Stage 2: serve with nginx (+ reverse proxy to the PHP API) ----
FROM nginx:1.29-alpine
ENV BACKEND_UPSTREAM=backend-php:80 \
    API_BASE_URL=/api
RUN apk add --no-cache curl
COPY docker/default.conf.template /etc/nginx/templates/default.conf.template
COPY docker/40-runtime-env.sh /docker-entrypoint.d/40-runtime-env.sh
RUN chmod +x /docker-entrypoint.d/40-runtime-env.sh && rm -f /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/frontend/browser /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD curl -fs http://localhost/ > /dev/null || exit 1
