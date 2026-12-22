FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py
ENV PYTHONUNBUFFERED=1 DATA_DIR=/app/data
CMD ["python", "/app/app.py"]
