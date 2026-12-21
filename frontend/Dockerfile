# Multi-stage build for the Angular UI
#   Stage 1 (build):   Node compiles the production bundle
#   Stage 2 (runtime): nginx serves only the static files - no Node, no node_modules

# ---------- Stage 1: build ----------
FROM node:24-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build -- --configuration production

# ---------- Stage 2: runtime ----------
FROM nginx:1.29-alpine AS runtime
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/frontend/browser /usr/share/nginx/html
EXPOSE 4200
HEALTHCHECK --interval=10s --timeout=5s --start-period=5s --retries=5 \
    CMD wget -q -O /dev/null http://127.0.0.1:4200/ || exit 1
