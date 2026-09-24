# MATRIC Frontend

React + TypeScript app built with **Vite**, **Chakra UI**, **TanStack Router**, and **TanStack Query**. The UI talks to the backend through a generated OpenAPI client in `src/client`.

> **Note:** This project is expected to be run with **Docker** for both development and production like testing.

---

## Code Structure

```
frontend/
  Dockerfile              # multi-stage build → Nginx
  .env                    # frontend runtime config (e.g. VITE_API_URL)
  index.html              # Vite entry
  public/                 # static assets

  src/
    client/               # generated OpenAPI client (do not hand‑edit)
    components/
      Common/             # shared widgets (Sidebar, UserMenu, etc.)
      …                   # feature components
    hooks/                # custom hooks (auth, queries, etc.)
    lib/                  # small utilities
    routes/               # route files/pages (Dashboard, Map, Emulator)
    theme.tsx             # Chakra theme and tokens
```

---

## Run with Docker

Build and run the frontend container:

```bash
docker compose build frontend
docker compose up -d frontend
```

Open the port exposed by your Compose stack (commonly `http://localhost:8080/` behind Nginx, or whatever you have mapped).

### Pointing to your API

The frontend reads the API base URL from `VITE_API_URL`.

Set it in `frontend/.env`:

```env
VITE_API_URL=http://localhost:8888
```

Rebuild if you changed `.env`:

```bash
docker compose build frontend && docker compose up -d frontend
```

---

## Generate / Refresh the OpenAPI Client

Whenever the backend schema changes:

1. Download the OpenAPI JSON from your backend (for example `http://localhost:8888/openapi.json`) into `frontend/openapi.json`.
2. Normalise operation IDs (optional but recommended):

   ```bash
   node modify-openapi-operationids.js
   ```

3. Generate the client:

   ```bash
   npm run generate-client
   ```

4. Commit the changes under `src/client/`.

You can perform steps 2–3 locally (Node 20) or inside a temporary Node container. The generated code is pure TypeScript.

---

## Screens & Capabilities

### Dashboard (Metrics) — `/`

- Select an **Agent (ap_id)** and a **Window (minutes)**.
- Renders time series lines for all numeric fields returned by the API for that agent within the chosen window.
- The UI groups the backend response by field key and charts each series. If a field is not returned by the API for the window, it won’t be drawn.

### Access Point Map — `/access-points`

- Displays access points on a map using their `Latitude`/`Longitude`.
- Click a marker to see a quick info card (for example, the `ap_id`).

### Emulator — `/emulator`

- Wizard to spin up **5G / WiFi / LiFi** emulators.
- Submitting a job sends it to the backend queue. The emulator subscriber runs an Ansible playbook which:
  - Authenticates as the agent (password grant).
  - Runs the matching emulator script:
    - `app/emulators/5g/emulate-5g.py`
    - `app/emulators/wifi/emulate-wifi.py`
    - `app/emulators/lifi/emulate-lifi.py`
  - Posts telemetry every 5 seconds to `/api/v1/agent_update/update`.
- Once running, agents appear in the **Dashboard** and on the **Access Point Map**.

---

## Troubleshooting

- **“No data in this window” on Dashboard**
  - Ensure the emulator is running and posting.
  - Increase the **Window (minutes)**.
  - Check backend metrics endpoint and emulator logs (inside the emulator subscriber container: `/var/log/emulators/<ap_id>.log`).

- **A field appears in InfluxDB but not on the chart**
  - The chart only renders keys returned by the **API**. If the API’s query/aggregation omits a field for the requested window, it will not be drawn. Verify the backend response for that window.

---

## Local Development (optional, without Docker)

If you prefer hot‑reload outside Docker:

```bash
cd frontend
# Use Node 20 (from .nvmrc)
fnm install && fnm use     # or: nvm install && nvm use
npm install
npm run dev
```

The dev server will read `VITE_API_URL` from `frontend/.env`.

---

## Useful NPM Scripts

- `dev` – Vite dev server with HMR (optional local workflow).
- `build` – production build (run by Dockerfile).
- `preview` – serve the built bundle locally.
- `generate-client` – regenerate the OpenAPI client.

---

If anything is unclear or you need another screen documented, open an issue and we’ll expand this README as the single source of truth for the frontend.
