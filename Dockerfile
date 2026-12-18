FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml ./
COPY src ./src
COPY config ./config
COPY contracts ./contracts
COPY tests ./tests
COPY experiments ./experiments
COPY tools ./tools
COPY scripts ./scripts
COPY docs ./docs
COPY README.md CHANGELOG.md LICENSE ./

RUN pip install --no-cache-dir PyYAML==6.0.2

ENV PYTHONPATH=/app/src

ENTRYPOINT ["python3", "-m", "prometheus_alert_burn_auditor.cli"]
CMD ["compare"]
