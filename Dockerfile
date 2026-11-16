FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CAREERCAST_NO_VENV=1 \
    HOST=0.0.0.0 \
    PORT=5000

WORKDIR /app
COPY requirements-run.txt .
RUN pip install -r requirements-run.txt && python -m spacy download en_core_web_sm

COPY . .

# Train the Milestone 2 models at build time so the container starts instantly.
RUN python -m milestone2.train || echo "Training skipped; the app trains on first start instead."

EXPOSE 5000
CMD ["python", "start.py", "--no-browser"]
