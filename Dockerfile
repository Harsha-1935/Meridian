FROM node:22-bookworm-slim AS ui
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
RUN npm run build
FROM python:3.13-slim-bookworm
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && useradd -m meridian && chown meridian /app
COPY backend/ backend/
COPY modules/ modules/
COPY sample_data/ sample_data/
COPY jobs.json skills.json LICENSE ./
COPY --from=ui /web/dist/ frontend/dist/
USER meridian
EXPOSE 8000
CMD ["sh","-c","exec uvicorn backend.main:app --no-access-log --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
