# mATRIC

mATRIC is an open source Multi Access Technology Intelligent Controller for all wired and wireless access points, including but not limited to 5G, WiFi and LiFi. It provides real time monitoring, analytics and closed loop control across all of them under a single management framework, and was developed at the Smart Internet Lab, University of Bristol.

Networks increasingly mix access technologies, wired and wireless. A venue might run 5G for wide area coverage, WiFi for general access and LiFi for dense interference free hotspots, yet each technology usually arrives with its own management stack and none of them coordinate. mATRIC closes that gap: it is technology agnostic, integrates heterogeneous access networks under one framework, and coordinates resources based on network conditions and user requirements.

## What the platform does

- **Real time and near real time control.** Collect metrics, evaluate them, and push commands back to the network within a closed loop.
- **One interface for every access technology.** Any access point, wired or wireless, is managed through the same endpoints, with vendor specific behaviour isolated in agents. 5G, WiFi and LiFi are supported today, and a new technology arrives as an agent rather than as a change to the core.
- **A data foundation.** PostgreSQL for platform metadata, InfluxDB for time series telemetry, and RabbitMQ for reliable messaging between components.
- **Open by design.** A documented REST API for third party applications, agent onboarding for new access points, and an open source codebase.
- **Conflict resolution.** When applications issue competing commands, a dedicated layer applies predefined rules and priorities so the network receives a consistent instruction.

## The three building blocks

**mATRIC Broker** manages data integration across the platform, combining a registry of access technology metrics, a time series database for continuous data streams, and a monitoring dashboard for analytics.

**Open API** is the interface between the platform, access technology applications and orchestration applications. It onboards applications, processes data collection requests, and manages service requests end to end.

**mAT Manager** oversees the access technologies through monitoring applications, which in turn manage xApps for each technology. It exposes monitored key performance indicators and runs profiling operations for performance and service optimisation.

## Where to go next

This documentation is organised by what you are trying to do.

**Understanding the platform.** [Architecture](concepts/architecture.md) describes how the components fit together and how data moves between them. [Agents](concepts/agents.md) covers the software that runs on each access point. [Data and messaging](concepts/data-and-messaging.md) covers the three stores and the queue. [Commands and conflict resolution](concepts/conflict-resolution.md) covers how a command is validated and dispatched.

**Running it.** [Run the platform locally](get-started/run-locally.md) takes a fresh clone to a working dashboard. [Configuration](get-started/configuration.md) documents every environment variable. [Troubleshooting](concepts/troubleshooting.md) covers the failures worth knowing about.

**Deploying it.** [Deploy on a server](deploy/server.md) describes the deployment as it is run. [The Cloudflare tunnel](deploy/cloudflare-tunnel.md) covers how traffic reaches the server. [Email](deploy/email.md) covers password reset delivery. [Operating a deployment](deploy/operations.md) covers health checks, backups, secret rotation and recovery.

**Integrating with it.** [Build an agent](guides/build-an-agent.md) covers supporting a new kind of access point. [Integrate a third party application](guides/integrate-an-application.md) covers authenticating and using the API from outside the platform. [Write an xApp](guides/write-an-xapp.md) walks through the worked example that closes the loop. [The emulator](guides/the-emulator.md) covers simulated access points. [Users, roles and authentication](users-and-authentication.md) describes the three kinds of caller and what each may do.

**The API.** The [API reference](https://matric-docs.redocly.app/openapi) is generated from the running backend and lists every endpoint with its request and response schemas.

## Licence

mATRIC is released under the BSD 3 Clause Licence. Copyright Smart Internet Lab, University of Bristol.