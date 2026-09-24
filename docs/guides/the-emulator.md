# The emulator

The emulator creates simulated access points that behave like real ones from the platform's point of view: they register, authenticate, post telemetry and accept commands. It exists so that the platform can be exercised without hardware, and so that a dashboard on a fresh deployment has something to show.

## What a run does

A request describes one or more groups of emulated access points, each with a technology, a count, a location, a number of client devices and a duration in minutes. For each access point the platform:

1. registers an agent with a generated identifier and a random password
2. resolves the location to coordinates and stores it in the agent's configuration
3. queues a job describing all of the above

A subscriber picks up the job and runs an Ansible playbook for the technology, `spinup_wifi.yml`, `spinup_5g.yml` or `spinup_lifi.yml` under `backend/app/playbooks`. The playbook launches one emulator process per access point with the credentials the platform just issued, capped at the requested duration. Each process then behaves as an agent, so it appears on the dashboard and the map and its telemetry can be charted within a few seconds.

Emulated agents are named `Emu-<location>-<short id>`, so they are recognisable in the agent list, and they remain registered after the run ends. They can be deleted like any other agent.

## From the dashboard

The Emulator page is a three step form: technology and location, then the counts and duration, then a summary and a submit button. The location can be a place name, which is resolved through Mapbox and needs `MAPBOX_TOKEN` in the deployment's environment, or a coordinate pair written as `lat,lon`, which needs nothing. A successful submission returns to the first step and shows the job number.

## From the API

```bash
curl -s -X POST https://demo.matric.uk/api/v1/emulator/spinup \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "emulators": [
      {
        "access_point_type": "WiFi",
        "num_access_points": 3,
        "locations": ["Bristol", "51.4545,-2.5879"],
        "num_devices": 20,
        "duration": 10
      }
    ]
  }'
```

`access_point_type` is `5G`, `WiFi` or `LiFi`, matched exactly. A user token or an application token is accepted. The response lists the agents created, with their identifiers and technology, and the job number.

## What runs where

The emulator processes run inside the emulator subscriber's container, which is part of the compose stack, not on the access point hardware. They talk to the backend by its service name on the compose network. This is why an emulated agent can appear instantly and why it needs no network beyond the stack.

The subscriber comes in two forms, `subscriber_emulator_linux.py` and `subscriber_emulator_windows.py`, for the two kinds of host the stack has been run on; the compose file selects the Linux one. Neither is covered by the test suite, since both shell out to Ansible against a real host.

## Limits

The request rejects a count over a thousand access points per group, and each emulator is a process, so the practical limit is the memory of the machine running the stack. A duration is enforced by Ansible's own timeout, so a run cannot outlive its request even if a process misbehaves. The platform's cooldown between commands applies to emulated agents exactly as to real ones.