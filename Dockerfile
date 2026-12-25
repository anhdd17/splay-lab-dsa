# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

# ---- build: cài package vào venv riêng --------------------------------------------------------
FROM base AS builder
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY pyproject.toml README.md ./
COPY backend/splayviz ./backend/splayviz
COPY frontend/public ./frontend/public
RUN pip install .

# ---- dev: thêm công cụ test, chạy pytest / thực nghiệm / xuất báo cáo -------------------------
FROM builder AS dev
RUN pip install ".[dev]" matplotlib
COPY backend/tests ./backend/tests
COPY backend/scripts ./backend/scripts
ENV PYTHONPATH=/app/backend
CMD ["python", "-m", "pytest", "-q"]

# ---- runtime: chỉ venv đã cài, chạy bằng user thường -----------------------------------------
FROM base AS runtime
RUN useradd --create-home --uid 1001 appuser
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "splayviz.api:app", "--host", "0.0.0.0", "--port", "8000"]
