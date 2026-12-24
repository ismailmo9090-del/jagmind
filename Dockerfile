FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV HOST=0.0.0.0 PYTHONMALLOC=malloc MALLOC_TRIM_THRESHOLD_=65536 MALLOC_ARENA_MAX=2
EXPOSE 8765
CMD ["python", "main.py"]
