FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --no-deps -r requirements.txt && mkdir -p /app/data && chown 10001:10001 /app/data
COPY server.py .
COPY web web
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LIAN_BIND=0.0.0.0 LIAN_DATA=/app/data
CMD ["python","server.py"]
