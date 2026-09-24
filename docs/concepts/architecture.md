# Architecture

mATRIC sits between the access networks it manages and the applications that want to reason about them. Access points run agents that report telemetry and accept commands. Applications authenticate, subscribe to data, and issue instructions. Between the two, the platform authenticates every caller, moves messages reliably, stores metadata and telemetry separately, and resolves competing instructions before they reach the network.

## Components

**The backend** is a FastAPI application. It exposes the REST API under `/api/v1`, authenticates users, agents and applications, and publishes work onto the message queue rather than performing it inline. Its routers divide along the lines of the API itself: tokens, users, agents, third party applications, telemetry updates, agent details, agent data, commands, metrics, the emulator, and the callback endpoints.

**Agents** run on the access points. Each one authenticates with the backend, onboards itself by sending its configuration and geolocation, and then posts telemetry on a schedule. A base agent provides that common behaviour; agents for particular hardware extend it with the vendor specific work of reading metrics and executing commands.

**PostgreSQL** holds the platform's metadata: users, agents, third party applications, credentials and registration details. The schema is managed with Alembic migrations.

**InfluxDB** holds the time series telemetry that agents post, and answers queries for a given agent over a given window.

**RabbitMQ** carries work between the API and the processes that do it. Publishers place requests on the queue and dedicated subscribers consume them, one for each kind of work: agent updates, agent details, agent data, commands, and the emulator.

**The frontend** is a React application built with Vite, served by Nginx. It presents the dashboard, the access point map, the emulator and the API documentation.

**Traefik** sits in front of both, routing requests to the frontend or the backend by path.

## How a telemetry update travels

An agent posts a JSON payload to the update endpoint. The backend authenticates the agent, publishes the payload to RabbitMQ, and returns immediately. The update subscriber consumes the message and writes it to InfluxDB, walking the JSON keys and values so the process stays agnostic to what any particular access technology reports. Because InfluxDB stores values with their types, agents must send correctly typed values in valid JSON.

The consequence worth understanding is that the API accepting an update means the payload was queued, not that it has been stored.

## How an application reads data

An application authenticates for a bearer token, then asks for the details of all active agents. That request is published to the queue, a subscriber gathers the details, and the result returns through a callback endpoint, which relays it over a WebSocket identified by a job number. The application uses the agent identifiers it receives to request data for a chosen agent and time range, which follows the same path.

This indirection is what allows the platform to serve subscriptions rather than only single responses: the application holds a socket open and receives results as they arrive, instead of polling.

## How a command reaches an access point

An application sends a command naming an agent. Before anything is dispatched, the conflict resolution layer considers it against other outstanding commands. Applications operate independently and can issue contradictory instructions, one asking an access point to switch off while another asks it to stay on, so the layer applies predefined rules and priorities and decides which instruction proceeds. The surviving command travels through the queue to the command subscriber, which calls the agent's own API on the access point.

An agent declares at onboarding which commands it can execute and the base URL to call, so the platform never assumes a vocabulary that a particular access point does not have.

## Closed loop control

Taken together these paths form a loop: telemetry flows from access points into storage, applications and xApps read it and decide, commands flow back out to the access points, and the effect appears in the next telemetry. That loop is what makes coordination across technologies possible, because the decision can be made with visibility of 5G, WiFi and LiFi at once, which no single technology controller can do.

## Authentication

All three kinds of caller authenticate at the same token endpoint and are distinguished by a login type. The token is a JSON Web Token carrying the subject and its scope, and it is presented as a bearer token on subsequent calls. Users additionally carry roles, and administrative operations such as registering agents or listing users require the administrator role.

## What runs where

In a deployment, each component runs as a container: the backend, the queue subscribers as separate processes from the same image, the frontend, PostgreSQL, InfluxDB, RabbitMQ, and Traefik. The subscribers share the backend image because they share its code and configuration, and differ only in the command they run.