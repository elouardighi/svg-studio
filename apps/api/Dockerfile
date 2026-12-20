# SVG Studio API
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg nodejs npm curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Renderer helper (resvg) lives in the monorepo; install its dependency if present.
RUN if [ -f /renderer/package.json ]; then cd /renderer && npm install --omit=dev; fi

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
