# Data and messaging

mATRIC keeps three stores and a message broker, and each exists because the others are wrong for its job. PostgreSQL holds facts that must be correct and are read constantly but change rarely. InfluxDB holds a growing river of measurements that are written far more often than they are read and are almost always queried by time. RabbitMQ holds nothing permanently at all: it decouples the moment a request is accepted from the moment it is carried out.

## PostgreSQL: who is allowed to do what

The relational store holds the platform's identities and permissions: users with their password hashes and roles, agents with their access point identifiers, password hashes and configurations, and third party applications with their API keys and permissions.

Everything in this store is small, mutable and consulted on nearly every request, since each call must resolve a token to a caller and check what that caller may do. The schema is managed with Alembic migrations, so a change to the models is accompanied by a migration rather than applied by hand, and a deployment can be brought to the current schema reproducibly.

The important property is that nothing here is derived. If this store is lost, no amount of telemetry will reconstruct which access points were registered or who could administer them, which makes it the part of the platform that most deserves a backup policy.

## InfluxDB: what the network is doing

The time series store holds telemetry. Every update an agent sends becomes a point, tagged as coming from an agent, timestamped at the moment of writing, with one field per key in the payload.

The measurement name is constructed from the agent's identifier, so each access point's telemetry lands in its own measurement rather than in a shared table, and a query for one access point does not have to filter through everything the platform has ever received.

Two consequences of the writer walking the payload dynamically are worth stating plainly. Fields appear because an agent sent them, not because anyone declared them, so a new metric requires no schema change and no platform release. And a value's type is fixed by what arrives, so an agent that sends a number as a string creates a string field that will not aggregate, and switching a field's type later produces a conflict rather than a correction.

The timestamp on a point is the time of writing rather than a time supplied by the agent. Under normal operation the difference is a fraction of a second and immaterial. After a queue backlog it is not, and points will carry the time they were processed.

## RabbitMQ: accepting work without doing it

The broker is what allows the API to answer immediately. When a request arrives that implies real work, the route authenticates the caller, publishes a message describing the work, and returns. A subscriber process consumes that message and performs the work in its own time.

Publishing goes through a single durable direct exchange, `default_exchange`, with a routing key naming the kind of work. The routing keys in use correspond to the operations the platform offers: `agent_details`, `send_command`, `emulator_spinup`, and the routing used for agent updates and agent data. Messages are published as JSON with a persistent delivery mode, so they survive a broker restart rather than vanishing with it.

Each kind of work has its own subscriber, and each subscriber runs as a separate container from the same backend image, differing only in the command it runs. The set mirrors the routing keys: agent updates, agent details, agent data, commands, and the emulator, with separate emulator subscribers for Linux and Windows hosts.

This design has one consequence that surprises users, experimenters and researchers reading the API for the first time. A successful response to an update or a command means the platform accepted and queued the request, not that it has been stored or executed. Confirmation of the outcome, where it exists at all, arrives through the callback path rather than in the response.

## Callbacks and WebSockets

Requests that produce results for an application cannot answer synchronously, because the work happens in a subscriber after the response has already been sent. The platform closes that gap with callbacks.

When an application requests agent details or agent data, the request carries a job number. The subscriber does the work and posts the result to a callback endpoint on the backend, quoting that job number, and the backend relays the result to the WebSocket client waiting under it. The application therefore holds a socket open and receives results as they arrive rather than polling for them, and the same mechanism serves a single response and a continuing subscription equally well.

The job number is the thread that ties the three parts together. It is issued when the request is made, travels with the message through the queue, and identifies which waiting client a result belongs to.

## Connection behaviour

The publisher establishes its connection when it is constructed, declares the exchange, and raises immediately if either step fails, so a backend that cannot reach the broker fails loudly rather than silently dropping work. Connections are configured with heartbeats disabled, which suits long lived consumer processes on a stable internal network but means a silently dropped connection is discovered on the next use rather than proactively.

In a deployment, all of this is internal. The broker, both databases and the subscribers sit on the container network with no public exposure, and only the API and the frontend are reachable from outside.

## Choosing where something belongs

For anyone extending the platform, the division is usually obvious once stated. If it describes who someone is or what they may do, it belongs in PostgreSQL and needs a migration. If it is a measurement that will be plotted or aggregated over time, it belongs in InfluxDB and needs nothing but an agent that sends it. If it is work that might take longer than a request should wait, it belongs on the queue with a subscriber to consume it and, if the caller needs the outcome, a callback to return it.