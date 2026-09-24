# Agents

An agent is the piece of mATRIC that runs on an access point. It is the platform's only means of learning what a radio is doing and its only means of changing it, so almost everything the platform can offer for a given technology depends on what its agent reports and accepts.

Agents exist because access points differ. A WiFi 7 access point, a 5G radio unit and a LiFi luminaire expose entirely different management interfaces, and the platform deliberately refuses to know about any of them. Instead it defines a contract, a base agent implements the half of that contract which is the same everywhere, and a specific agent implements the half that is not.

## The division of labour

The base agent handles authentication, token lifetime, payload construction and the update loop. It knows how to talk to mATRIC and nothing at all about radios.

A specific agent subclasses it and implements one method, `collect_data`, which returns a dictionary of whatever that access point can report. In the base class the method deliberately raises `NotImplementedError`, so an agent that has not been extended fails immediately and loudly rather than running and reporting nothing.

A minimal extension looks like this:

```python
from base_agent import BaseAgent
from typing import Dict, Any


class SpecificAgent(BaseAgent):
    def collect_data(self) -> Dict[str, Any]:
        return {
            "ap_id": self.ap_id,
            "geolocation": "sample_location",
            "other_data": "sample_data",
        }


if __name__ == "__main__":
    SpecificAgent().run()
```

Everything else in this page is provided for you by the base class.

## Registration comes first

An agent cannot introduce itself. Before it runs, an administrator registers it through the API, supplying an access point identifier, a password and a configuration. The platform stores the identifier and a hash of the password, and the credentials are then placed in the agent's settings and deployed with it to the access point.

This ordering is deliberate. It means an unknown device cannot join the platform by asserting an identity, and it means the platform holds a record of every access point it is willing to hear from before the first packet arrives.

## Settings

An agent reads its identity and behaviour from a settings module:

```python
class Settings:
    ap_id: str = "<identifier given at registration>"
    token_url: str = "http://127.0.0.1:8000/token"
    agent_password: str = "<password given at registration>"
    update_url: str = ""
    update_interval: int = 10  # Time in seconds
    token_refresh_threshold: int = 30  # Time in seconds before token expiry to refresh
```

The identifier and password must match the registration. The two URLs point at the platform the agent belongs to, and are the values to change when moving an agent between a local stack and a deployment. The update interval governs how often telemetry is posted, and the refresh threshold governs how early the agent renews its token.

The default values shown are placeholders from the example, and the password in particular must be replaced with the one issued at registration.

## Authentication and token lifetime

The agent authenticates at the token endpoint with a login type of `agent`, presenting its identifier as the username and its password. The platform returns an access token and the number of seconds until it expires, and the agent records the expiry rather than the duration, so the decision to refresh is a comparison against the clock rather than a countdown that a pause would invalidate.

Before every send, the agent checks how long the token has left. If that is less than the refresh threshold, it authenticates again. This is why the threshold should comfortably exceed the update interval: an agent posting every ten seconds with a threshold of thirty always renews before a token can lapse mid flight.

If the expiry is not set at all, which is the state after a failed first authentication, the agent authenticates before continuing.

## The update loop

The run loop is straightforward: authenticate once, then repeatedly collect data, send it, and sleep for the update interval.

Each send wraps the collected dictionary in an envelope carrying the access point identifier alongside the payload, and presents the bearer token in the `Authorization` header:

```json
{
  "ap_id": "12345678",
  "payload": { }
}
```

The payload is passed through the platform without interpretation and written to InfluxDB by walking its keys and values. Two consequences follow for anyone writing `collect_data`. Values must carry the type they are meant to have, because a number sent as a string will be stored as a string and will not chart or aggregate. And keys should stay stable between updates, because each key becomes a field that applications and the dashboard look for by name.

## Configuration and commands

Beyond telemetry, an agent declares what it can do. The configuration registered for an agent describes its geolocation, the base URL at which it accepts commands, and the list of commands it can execute:

```json
{
  "geolocation": {"lat": "value", "long": "value"},
  "api_url": "base_api_url",
  "commands": ["command0", "command1"]
}
```

The geolocation is what places the access point on the dashboard map. The command list is what third party applications read when deciding what they may ask of this access point, so an application never has to guess at a vocabulary. When a command is dispatched, the platform calls the agent's own base URL with the agent identifier appended, which means the developer of the agent decides what that endpoint looks like and how it executes the instruction on the hardware.

## Failure behaviour

The base agent catches exceptions around authentication, refresh and sending, printing the error and continuing rather than exiting. A network outage or a backend restart therefore produces a gap in telemetry rather than a dead agent, and the loop recovers on its own when the platform returns.

Two caveats worth knowing. A failure inside `collect_data` propagates out of the loop and stops the agent, so an extension that reads from hardware should handle its own errors and return what it can. And because a failed send is logged rather than retried, telemetry lost during an outage is lost rather than backfilled.

## Writing an agent for a new access point

The work is to implement `collect_data` for the hardware in question: read whatever the access point exposes, whether that is an HTTP interface, a command line tool or a vendor library, and return it as a flat dictionary of correctly typed values. Then implement the command endpoint at the base URL declared in the configuration, so instructions can be executed. Register the agent, place the issued credentials in its settings, deploy it, and it will onboard itself on first run.