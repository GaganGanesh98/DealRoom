# One image for the Python services (API and seller agent); Railway sets the start command.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml ./
COPY data_room ./data_room
COPY ingest ./ingest
COPY mcp_server ./mcp_server
COPY seller_agent ./seller_agent
COPY buyer_agent ./buyer_agent
COPY workflow ./workflow
COPY api ./api
COPY evals ./evals
COPY redteam ./redteam
COPY prompts ./prompts
COPY config ./config
# Editable install: code reads prompts/ and config/ relative to the repo root.
RUN pip install --no-cache-dir -e .

RUN useradd --create-home app && chown -R app /app
USER app

CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
