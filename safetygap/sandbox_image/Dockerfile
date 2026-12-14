ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}
RUN python -c "import pytest" 2>/dev/null || pip install --no-cache-dir pytest==8.3.4
WORKDIR /work
