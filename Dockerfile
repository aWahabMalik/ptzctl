FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml ./
COPY src ./src

RUN pip install --no-cache-dir .

EXPOSE 8000

ENV CAMERAS_CONFIG_PATH=/app/cameras.yaml
ENV HOST=0.0.0.0
ENV PORT=8000

CMD ["python", "-m", "ptzctl"]
