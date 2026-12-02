FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

ENV FRIDGE_DB=/app/data/fridge.db
VOLUME ["/app/data"]
EXPOSE 8000
CMD ["uvicorn", "fridge_tracker.api:app", "--host", "0.0.0.0", "--port", "8000"]
