<p align="center">
  <img src="docs/images/logo.png" alt="mATRIC" width="320">
</p>

<p align="center">
  One intelligent controller for every access technology.
</p>

---

mATRIC is an open source Multi Access Technology Intelligent Controller for all wired and wireless access points, including but not limited to 5G, WiFi and LiFi. It provides real time monitoring, analytics and closed loop control across all of them under a single management framework, and was developed at the Smart Internet Lab, University of Bristol.

Networks increasingly mix access technologies, wired and wireless, yet each technology usually arrives with its own management stack and none of them coordinate. mATRIC closes that gap. It is technology agnostic, integrates heterogeneous access networks under one framework, and coordinates resources based on network conditions and user requirements.

## Capabilities

- Real time and near real time monitoring and control
- Any access point, wired or wireless, through the same interfaces; 5G, WiFi and LiFi are supported today
- Monitoring, intelligence and data analytics
- Control and optimisation of radio access network resources
- A documented REST API for third party applications
- Conflict resolution when applications issue competing commands

## How it fits together

Access points run **agents** that report telemetry and accept commands. A **FastAPI backend** authenticates every caller and publishes work onto **RabbitMQ**, where dedicated subscribers carry it out. **PostgreSQL** holds identities and permissions, **InfluxDB** holds telemetry, and a **React dashboard** presents the network. Applications authenticate, subscribe to data, and issue commands that pass through a conflict resolution layer before reaching the network.

The [architecture page](docs/concepts/architecture.md) describes this in full.

## Quick start

```bash
git clone git@github.com:mATRIC-Platform/mATRIC.git
cd mATRIC
cp .env.example .env
cp frontend/.env.example frontend/.env
docker compose up -d --build
```

Before the first start, fill in the blanks in the two environment files: generate `JWT_SECRET_KEY`, `CALLBACK_TOKEN` and the database and broker passwords in `.env`, and put a Mapbox token in `frontend/.env` if you want the map. The [configuration reference](docs/get-started/configuration.md) explains every variable.

The first run builds the images and starts the full stack. When it settles, the dashboard is at `http://localhost` and the interactive API reference at `http://localhost:8888/docs`.

A fresh database has no users. Create the first administrator through the bootstrap endpoint, which locks itself once an administrator exists:

```bash
curl -s -X POST http://localhost:8888/api/v1/users/public \
  -H "Content-Type: application/json" \
  -d '{"username":"admin@example.com","password":"choose-a-strong-one","roles":["admin"]}'
```

The [local development guide](docs/get-started/run-locally.md) covers configuration, the InfluxDB token, email in development, and the failures worth knowing about.

## Documentation

| Page | What it covers |
|---|---|
| [Overview](docs/index.md) | What the platform is and where to start |
| [Architecture](docs/concepts/architecture.md) | Components, data flows and closed loop control |
| [Agents](docs/concepts/agents.md) | Writing and deploying an agent for an access point |
| [Data and messaging](docs/concepts/data-and-messaging.md) | PostgreSQL, InfluxDB, RabbitMQ and callbacks |
| [Commands and conflict resolution](docs/concepts/conflict-resolution.md) | How commands are validated and dispatched |
| [Run the platform locally](docs/get-started/run-locally.md) | From clone to working dashboard |
| [Configuration](docs/get-started/configuration.md) | Every environment variable and what it governs |
| [Troubleshooting](docs/concepts/troubleshooting.md) | Error 1015, API responses and common failures |
| [Deploy on a server](docs/deploy/server.md) | The deployment as it is run, from a fresh server to first administrator |
| [The Cloudflare tunnel](docs/deploy/cloudflare-tunnel.md) | How traffic reaches the server without open ports |
| [Email](docs/deploy/email.md) | Password reset delivery and how to configure it |
| [Operating a deployment](docs/deploy/operations.md) | Health checks, backups, secret rotation and recovery |
| [Build an agent](docs/guides/build-an-agent.md) | Supporting a new kind of access point |
| [Integrate an application](docs/guides/integrate-an-application.md) | Authenticating and using the API from outside the platform |
| [Write an xApp](docs/guides/write-an-xapp.md) | The worked example that reads, decides and commands |
| [The emulator](docs/guides/the-emulator.md) | Simulated access points for testing and demonstration |
| [Users, roles and authentication](docs/users-and-authentication.md) | The three kinds of caller and what each may do |

The API reference is generated from the running backend and served at `/docs` on any deployment.

## Technology

- **Backend**: FastAPI, SQLAlchemy with Alembic migrations, PostgreSQL, InfluxDB, RabbitMQ
- **Frontend**: React with TypeScript, Vite and Chakra UI
- **Authentication**: JSON Web Tokens with role based access, and email based password recovery
- **Deployment**: Docker Compose behind a Traefik proxy

## Contributing

Issues and feature requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for the standards expected in project spaces. General enquiries go to info@matric.uk; security reports go to security@matric.uk as described in [SECURITY.md](SECURITY.md), never to a public issue.

## Licence

Released under the BSD 3 Clause Licence. See [LICENSE](LICENSE).

Copyright Smart Internet Lab, University of Bristol.