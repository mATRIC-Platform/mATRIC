# Build an agent for a new access point

An agent is the software that runs on, or beside, an access point and represents it to the platform. It authenticates, sends telemetry on a schedule, and exposes an endpoint through which the platform delivers commands. The [agents concept page](../concepts/agents.md) describes how this fits together; this guide is the practical sequence for supporting a new kind of hardware.

## What the platform provides

`backend/app/agent/base_agent.py` is a base class that already does the parts every agent shares:

- authenticating with the identifier and password issued at registration, and refreshing the token before it expires
- posting telemetry to the update endpoint at a fixed interval
- retrying after failures rather than stopping

`backend/app/agent/settings.py` holds the values an agent needs, and `specefic_agent.py` is a minimal example that subclasses the base and returns placeholder data. A new agent is a subclass that replaces one method.

## Step one: register the agent

Registration is done by an administrator, before the agent runs, through the API reference at `/docs` or with a request:

```bash
curl -s -X POST https://demo.matric.uk/api/v1/agents/ \
  -H "Authorization: Bearer <administrator token>" \
  -H "Content-Type: application/json" \
  -d '{
    "ap_id": "lab-ap-07",
    "password": "<a generated password>",
    "configuration": {
      "geolocation": {"lat": "51.4545", "long": "-2.5879"},
      "api_url": "http://192.168.10.7:9000",
      "commands": ["turn_on", "turn_off", "set_channel"]
    }
  }'
```

Three things in the configuration matter to the platform:

`geolocation` places the access point on the map. `api_url` is where the platform will deliver commands: it posts to `api_url/<ap_id>` with a JSON body of `{"command": "..."}`, so something at that address must accept the request. `commands` is the vocabulary the platform will allow; a command not in this list is refused before it is queued, so the list should contain only what the agent can carry out.

## Step two: implement data collection

Subclass `BaseAgent` and implement `collect_data`, returning a flat dictionary of numeric values keyed by metric name:

```python
from base_agent import BaseAgent


class WifiSevenAgent(BaseAgent):
    def collect_data(self):
        stats = self.read_from_hardware()
        return {
            "ap_rx_bytes": stats.rx_bytes,
            "ap_tx_bytes": stats.tx_bytes,
            "connected_clients": stats.clients,
            "channel": stats.channel,
        }
```

How `read_from_hardware` works is entirely the hardware's business: a vendor library, a command line tool parsed with a regular expression, an HTTP interface on the device, or a file in `/sys`. The platform sees only the dictionary.

The values should be numbers. Each key becomes a field in the time series store and a metric the dashboard can chart; a string value is stored but cannot be drawn. Keep the keys stable across versions of the agent, since they are what dashboards and xApps refer to.

## Step three: accept commands

The platform delivers a command by posting to the address declared in `api_url`. The agent, or a small service beside it, must listen there:

```python
from flask import Flask, request

app = Flask(__name__)

@app.post("/<ap_id>")
def command(ap_id):
    command = request.json["command"]
    if command == "turn_off":
        hardware.radio_off()
    elif command == "turn_on":
        hardware.radio_on()
    return {"status": "ok"}
```

The platform records that a command was sent and enforces a cooldown between commands to the same agent; it does not wait for the command to complete or check the result. If the outcome matters, the agent should reflect it in its next telemetry.

## Step four: configure and run

Put the registration details into the agent's settings:

```python
class Settings:
    ap_id = "lab-ap-07"
    agent_password = "<the password given at registration>"
    token_url = "https://demo.matric.uk/api/v1/token"
    update_url = "https://demo.matric.uk/api/v1/agent_update/update"
    update_interval = 10
    token_refresh_threshold = 30
```

Then run it. On first authentication the platform marks the agent as onboarded and it appears on the dashboard and the map. From then on it posts telemetry every `update_interval` seconds.

## What to check

The agent shows on the dashboard's agent list once it has authenticated. Selecting it should show the metric names returned by `collect_data` within a couple of update intervals. Sending a command from the dashboard should reach the address in `api_url`; if it does not, the command subscriber's log on the platform side says why, and the most common reason is that the address is not reachable from the container network.