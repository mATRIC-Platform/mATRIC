FROM tiangolo/uvicorn-gunicorn-fastapi:python3.10

WORKDIR /app/

# Install Poetry
RUN curl -sSL https://install.python-poetry.org | POETRY_HOME=/opt/poetry python && \
    ln -s /opt/poetry/bin/poetry /usr/local/bin/poetry && \
    poetry config virtualenvs.create false

# Copy poetry files
COPY ./pyproject.toml ./poetry.lock* /app/

# INSTALL_DEV=true also installs the development dependencies
ARG INSTALL_DEV=false

# Base system deps (keep ssh tools for Ansible use)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates git build-essential sshpass openssh-client \
 && rm -rf /var/lib/apt/lists/*

# packaging 25 breaks the Poetry install on this base image, so it is pinned
# below 25 before Poetry runs.
RUN python -m pip install --no-cache-dir --upgrade pip setuptools wheel && \
    python -m pip install --no-cache-dir "packaging<25.0"

# Install deps via poetry (uses system interpreter, no venv)
RUN bash -lc 'if [ "$INSTALL_DEV" = "true" ]; then poetry install --no-root; else poetry install --no-root --only main; fi'

ENV PYTHONPATH=/app

# App files
COPY ./scripts/ /app/
COPY alembic.ini /app/
COPY ./prestart.sh /app/
COPY ./tests-start.sh /app/
COPY app /app/app

# Ansible and requests are installed into the image's own interpreter, and
# /usr/bin/python3 is pointed at it so that playbooks which name that path
# see the same packages.
RUN /usr/local/bin/python3 -m pip install --no-cache-dir \
      "ansible==9.*" \
      "requests==2.32.3" && \
    ln -sf /usr/local/bin/python3 /usr/bin/python3 && \
    ln -sf /usr/local/bin/pip3   /usr/bin/pip3

# Make sure anything invoking ansible uses the pip installed launcher
ENV ANSIBLE_PLAYBOOK_BIN=/usr/local/bin/ansible-playbook

# No CMD here; compose sets it per service
