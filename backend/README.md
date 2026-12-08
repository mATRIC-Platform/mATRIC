# mATRIC backend

The FastAPI service behind the platform: it authenticates users, agents and third party applications, accepts telemetry from agents, serves it to the dashboard and to applications, and routes commands back to access points through RabbitMQ. PostgreSQL holds identities and registrations, InfluxDB holds telemetry.

The documentation lives in the repository's `docs/` folder and is the reference for this service:

| Topic | Page |
|---|---|
| How the components fit together | [Architecture](../docs/concepts/architecture.md) |
| What an agent does and how it joins the platform | [Agents](../docs/concepts/agents.md) |
| The stores and the queue | [Data and messaging](../docs/concepts/data-and-messaging.md) |
| How a command is validated and dispatched | [Commands and conflict resolution](../docs/concepts/conflict-resolution.md) |
| Every environment variable | [Configuration](../docs/get-started/configuration.md) |
| Running the stack on a laptop | [Run the platform locally](../docs/get-started/run-locally.md) |
| Users, roles and the three kinds of caller | [Users and authentication](../docs/users-and-authentication.md) |

The interactive API reference is served by every deployment at `/docs`, and the published copy is linked from the [documentation index](../docs/index.md).

## Layout

```
app/
  main.py            application, routers and the OpenAPI document
  config.py          settings, read from the environment
  auth.py            tokens and the dependencies that enforce them
  database.py        the data access layer over PostgreSQL
  models.py          SQLAlchemy models and Pydantic schemas
  routes/            one router per endpoint group
  rabbitmq/          publisher, consumer and the subscribers that do the work
  utils/             InfluxDB access, callbacks, mail, websockets
  agent/             the base agent that runs on an access point
  emulators/         simulated 5G, WiFi and LiFi access points
  playbooks/         the Ansible playbooks that start emulators
  xapp/              a worked example of an application that closes the loop
  alembic/           database migrations
tests/               the test suite, which needs no running services
```

## Working on it

Dependencies are managed with Poetry and the service runs on Python 3.12.

```bash
poetry install --with dev
poetry run ruff check . && poetry run ruff format --check .
poetry run mypy app
poetry run python -m pytest tests/ -q
```

The same checks run in continuous integration on every pull request. If a change alters the API, export `openapi.json` again from the running service and commit it, as the [contributing guide](../CONTRIBUTING.md) describes.
