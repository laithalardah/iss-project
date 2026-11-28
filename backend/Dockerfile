FROM node:22-alpine AS frontend-deps
WORKDIR /build
COPY frontend/package.json ./package.json
RUN npm install --omit=dev --no-audit --no-fund \
    && mkdir -p /out/vendor \
    && cp node_modules/keycloak-js/lib/keycloak.js /out/vendor/keycloak.js

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/
COPY frontend/index.html frontend/style.css frontend/app.js ./frontend/
COPY --from=frontend-deps /out/vendor ./frontend/vendor/
EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
