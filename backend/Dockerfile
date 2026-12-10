# Stage 0, the builder, installs the dependencies into a virtual environment.
# Poetry and the compiler toolchain exist only here.
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    POETRY_VIRTUALENVS_CREATE=false

# Debian's mirrors are reached over HTTPS, since some networks allow nothing
# else out; the base image ships the certificate bundle, so this is safe to
# do before the first apt-get.
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev \
 && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv \
 && pip install --no-cache-dir "poetry==2.3.3"

WORKDIR /app/
COPY ./pyproject.toml ./poetry.lock* /app/

# INSTALL_DEV=true also installs the development dependencies
ARG INSTALL_DEV=false
RUN if [ "$INSTALL_DEV" = "true" ]; then poetry install --no-root; else poetry install --no-root --only main; fi \
 && pip install --no-cache-dir "ansible==9.*" \
 && pip uninstall -y poetry poetry-core \
 && rm -rf /root/.cache


# Stage 1, the runtime, carries the virtual environment and the application.
FROM python:3.12-slim

ENV PYTHONPATH=/app \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    ANSIBLE_PLAYBOOK_BIN=/opt/venv/bin/ansible-playbook

# Debian's current security fixes are applied first, so the image carries
# them even when the base image has not been rebuilt yet. Then the runtime
# tools: the Postgres client library, and what Ansible needs to reach the
# emulated hosts. APT_REFRESH takes part in the layer's cache key; CI passes
# the date, so a cached layer is never more than a day behind Debian.
ARG APT_REFRESH=unset
RUN echo "security refresh ${APT_REFRESH}" \
 && sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update && apt-get upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends \
    ca-certificates curl git libpq5 openssh-client sshpass \
 && rm -rf /var/lib/apt/lists/*

COPY --from=builder /opt/venv /opt/venv

# Playbooks name /usr/bin/python3 as their interpreter. A symlink would not
# do: Python resolves it and starts the bare interpreter without the virtual
# environment's packages, so the emulators fail on their first import. A
# wrapper that executes the environment's own interpreter by its real path
# activates it properly.
RUN printf '#!/bin/sh\nexec /opt/venv/bin/python3 "$@"\n' > /usr/bin/python3 \
 && chmod 755 /usr/bin/python3

WORKDIR /app/

# Application files
COPY ./scripts/ /app/
COPY alembic.ini prestart.sh /app/
COPY app /app/app

# The start scripts live outside /app so that a development bind mount of
# the source tree does not hide them.
COPY start.sh start-reload.sh /
RUN chmod +x /start.sh /start-reload.sh /app/prestart.sh

EXPOSE 80

# Compose overrides this per service; the API is the default.
CMD ["/start.sh"]
