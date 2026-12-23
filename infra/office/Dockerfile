# Development-only container for checking generated Office files with a real engine.
# Not part of the app image. See docs/qa.md for how to run it.
FROM python:3.14-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libreoffice-calc-nogui libreoffice-writer-nogui poppler-utils \
      fonts-crosextra-carlito fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements-dev.txt /tmp/requirements-dev.txt
RUN pip install --no-cache-dir -r /tmp/requirements-dev.txt
WORKDIR /work/backend
