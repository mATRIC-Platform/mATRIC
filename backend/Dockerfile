FROM python:3.12-slim

WORKDIR /app/

ENV PYTHONPATH=/app \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    POETRY_VIRTUALENVS_CREATE=false \
    ANSIBLE_PLAYBOOK_BIN=/usr/local/bin/ansible-playbook

# Runtime tools: the Postgres client library, and what Ansible needs to reach
# the emulated hosts.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl git libpq5 openssh-client sshpass \
 && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "poetry==2.1.3"

COPY ./pyproject.toml ./poetry.lock* /app/

# INSTALL_DEV=true also installs the development dependencies
ARG INSTALL_DEV=false

# The compiler toolchain is present only while the dependencies install, so
# that any package without a prebuilt wheel can build, and is removed again
# in the same layer so the image does not carry it.
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev \
 && if [ "$INSTALL_DEV" = "true" ]; then poetry install --no-root; else poetry install --no-root --only main; fi \
 && pip install --no-cache-dir "ansible==9.*" \
 && apt-get purge -y --auto-remove build-essential libpq-dev \
 && rm -rf /var/lib/apt/lists/* /root/.cache

# Application files
COPY ./scripts/ /app/
COPY alembic.ini prestart.sh tests-start.sh /app/
COPY app /app/app

# The start scripts live outside /app so that a development bind mount of
# the source tree does not hide them.
COPY start.sh start-reload.sh /
RUN chmod +x /start.sh /start-reload.sh /app/prestart.sh

EXPOSE 80

# Compose overrides this per service; the API is the default.
CMD ["/start.sh"]
