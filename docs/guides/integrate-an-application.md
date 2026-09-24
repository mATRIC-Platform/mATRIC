# Integrate a third party application

A third party application is any software that uses the platform's data or sends commands without being part of the platform: a monitoring tool, an optimisation service, a research script. It authenticates with its own credentials, separate from any user, so it can be granted and revoked independently.

## Registration

An administrator registers the application with a name and an API key:

```bash
curl -s -X POST https://demo.matric.uk/api/v1/third_party_apps/ \
  -H "Authorization: Bearer <administrator token>" \
  -H "Content-Type: application/json" \
  -d '{"app_name": "coverage-optimiser", "api_key": "<a generated key>", "permissions": {"read": true, "command": true}}'
```

The key is chosen at registration rather than issued, so generate it with the same care as any other secret. The `permissions` object is stored with the application and returned when it is read back; the platform does not currently enforce it, so it serves as a record of intent rather than a control. Every registered application can read data and send commands.

## Authentication

The application exchanges its name and key for a token at the same endpoint users and agents use, distinguished by `login_type`:

```bash
curl -s -X POST "https://demo.matric.uk/api/v1/token/?login_type=third_party_app" \
  -d "username=coverage-optimiser&password=<the key>"
```

The response carries `access_token` and `expires_in`. The token lasts sixty minutes; the application is expected to request a new one before then, since there is no refresh endpoint. Every subsequent request sends it as `Authorization: Bearer <token>`.

## What an application can do

**Discover agents.** `POST /api/v1/agent_details/request_all_agents_details` queues a request and returns a job number. The result, a list of every registered agent with its configuration and onboarding state, arrives through a websocket at `/api/v1/callback/agent_details/ws/<job number>`. Connect to it after receiving the job number; if the result is ready first it is held until the connection arrives.

**Read historical data.** `POST /api/v1/agent_data/request_agent_data?agent_id=...&start_time=...&end_time=...` works the same way, with the result at `/api/v1/callback/agent_data/ws/<job number>`. Times are RFC3339 with a trailing Z. The result is a list of records, each with the field name, value and timestamp, in the order the store returned them.

**Send a command.** `POST /api/v1/send_command?agent_id=...&command=...` validates the command against the agent's declared vocabulary, checks the cooldown, records it, and queues it for delivery. The response carries a job number; a 400 means the agent does not declare that command, a 404 that the agent does not exist, and a 409 that another command reached the same agent too recently. The [conflict resolution page](../concepts/conflict-resolution.md) explains the cooldown.

**Run the emulator.** `POST /api/v1/emulator/spinup` accepts the same request the dashboard's emulator wizard sends, described on the [emulator page](the-emulator.md).

The metrics endpoints under `/api/v1/metrics` are for the dashboard and accept user tokens only; an application uses the queued data request instead.

## The pattern

Two of the three calls are asynchronous: a request returns a job number, and the answer arrives on a websocket named by that number. This is deliberate. Gathering agent details or a day of telemetry takes time, and the queue lets the API answer immediately and the work happen elsewhere. An application therefore needs a websocket client alongside its HTTP client. The [xApp guide](write-an-xapp.md) shows a complete example of the sequence in Python.

## Revocation

Deleting the application, `DELETE /api/v1/third_party_apps/<name>` as an administrator, stops new tokens being issued. Tokens already issued remain valid until they expire, up to sixty minutes, since they are verified by signature rather than by lookup. Changing the key with a `PUT` has the same effect and the same lag.