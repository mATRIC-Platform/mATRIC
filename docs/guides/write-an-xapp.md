# Write an xApp

An xApp is an application that closes the loop: it reads what the platform knows, decides something, and acts through a command. The platform ships one in `backend/app/xapp/xapp_app.py`, written as a worked example of the whole sequence, and this guide walks through it.

## What it does

The example performs three steps in order, each against the API as a registered third party application:

1. Request the details of every agent, receive them over a websocket, and save them.
2. Request one agent's telemetry for a time window, receive it over a websocket, and save it.
3. Send one command to that agent and log the response.

Everything it needs is in `xapp_settings.json` beside it:

| Setting | Meaning |
|---|---|
| `base_url` | The API, for example `https://demo.matric.uk` |
| `websocket_base_url` | The same host with a websocket scheme, `wss://demo.matric.uk` |
| `app_username`, `app_password` | The application's registered name and key |
| `agent_id` | Which agent to read and command |
| `agent_start_time`, `agent_end_time` | The window to read, RFC3339 with a trailing Z |
| `agent_command` | The command to send, which must be in the agent's declared list |
| `websocket_timeout_seconds` | How long to wait for a result before giving up |
| `log_dir` | Where results are written |

The password belongs to the deployment and must not be committed; the file in the repository has it blank.

## Running it

From the backend directory, with the settings filled in:

```bash
python app/xapp/xapp_app.py
```

The log shows each step: the token being obtained, the job number for the details request, the websocket receiving the agent list, and so on through to the command's response. Results are written as JSON under `log_dir`, named by job number so runs do not overwrite one another.

## The shape of a real xApp

The example runs once and stops. A real xApp usually loops, and the loop looks like this:

```python
token = authenticate()

while True:
    details = request_and_await("agent_details/request_all_agents_details", token)
    for agent in agents_of_interest(details):
        data = request_and_await(f"agent_data/request_agent_data?agent_id={agent}&...", token)
        decision = decide(data)
        if decision:
            send_command(agent, decision, token)
    sleep(interval)
```

Three things the example handles that a loop must keep handling.

**Tokens expire.** After sixty minutes the API answers 401. Authenticate again when that happens, or before, by tracking `expires_in`.

**Results arrive out of band.** Each request returns a job number; the result arrives on the websocket for that number. The example connects after the request and waits up to `websocket_timeout_seconds`; the details callback holds a result for a connection that arrives late, so the order does not matter for that one.

**Commands can be refused.** A 409 means the agent had a command too recently and the platform discarded this one; the loop should treat that as expected rather than as an error, and try again after the cooldown. A 400 means the command is not in the agent's vocabulary, which is a configuration mistake to fix rather than retry.

## Where to run it

An xApp is a client of the API and can run anywhere that can reach it: on the platform server, on a laptop, or on a machine in the testbed. It needs only Python, `requests` and `websockets`. If it runs on the platform server, `base_url` can point at the backend container directly and bypass the tunnel and its rate limit, which matters for a loop that polls often.