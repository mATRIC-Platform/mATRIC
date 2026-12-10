# Deploy on a server

The platform runs on a single Linux server with Docker Compose, the same way it runs locally, with two differences: the proxy terminates traffic for a real domain, and the containers restart on their own. This page describes the deployment as it is actually run at `demo.matric.uk`, so that a second deployment can follow the same path.

## What the server needs

Ubuntu with Docker and the Compose plugin installed from Docker's own repository rather than the distribution's, since the distribution package is often too old to understand the compose files.

Memory is the constraint that bites. The stack runs comfortably in two gigabytes, but building the frontend image needs more than a small instance provides, and a machine with under a gigabyte fails part way through that build with a heap exhaustion error rather than at run time. Four gigabytes is a sensible size, and on a smaller machine a swap file of two gigabytes lets the build complete:

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

The server does not need any inbound ports opened when the Cloudflare tunnel described on the [next page](cloudflare-tunnel.md) is used, which is one reason for using it.

## Get the code and configure it

```bash
git clone https://github.com/mATRIC-Platform/mATRIC.git
cd mATRIC
cp .env.example .env
cp frontend/.env.example frontend/.env
```

The second file holds the Mapbox token the frontend build bakes into the bundle; without it the access point map shows no tiles. Put the token in `VITE_MAPBOX_TOKEN` there and in `MAPBOX_TOKEN` in `.env`, which the backend uses for place name lookups. A token created for the deployment at `https://account.mapbox.com` is preferable to one shared with another machine, since it can be revoked on its own.

Every value in `.env` is described in the [configuration reference](../get-started/configuration.md). For a deployment the ones that differ from local work are:

| Variable | Value on a deployment |
|---|---|
| `DOMAIN` | The public hostname, for example `demo.matric.uk` |
| `ENVIRONMENT` | `production` |
| `BACKEND_CORS_ORIGINS` | The public origin, for example `https://demo.matric.uk`. Leave empty if the frontend is served from the same host as the API, which it is in this layout. |
| `SERVER_HOST` | The public origin with scheme, used to build the links in password reset emails |
| `JWT_SECRET_KEY`, `CALLBACK_TOKEN`, `POSTGRES_PASSWORD`, `RABBITMQ_PASSWORD`, `INFLUXDB_PASSWORD` | Generated for this deployment and never reused from any other machine |
| `SMTP_*` and `EMAILS_FROM_EMAIL` | A real mail server, described on the [email page](email.md) |
| `CLOUDFLARE_TUNNEL_TOKEN` | The token for this server's tunnel |

Generate each secret rather than inventing it:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

`JWT_SECRET_KEY` in particular must be at least thirty two bytes; the token library warns on every request when it is shorter.

## Start the stack

A deployment uses three compose files together and deliberately omits the override file, which carries the development settings such as the hot reloading backend and the exposed database ports:

```bash
docker compose -f docker-compose.yml -f docker-compose.traefik.yml -f docker-compose.cloudflare.yml up -d --build
```

Every later command on the server uses the same three file arguments. A shell alias saves typing them:

```bash
alias matric='docker compose -f docker-compose.yml -f docker-compose.traefik.yml -f docker-compose.cloudflare.yml'
```

The first run builds both images and starts the containers. Check them with `matric ps`; every container should be `Up` and `mq` marked healthy.

## Deploying on an internal network

A deployment reached only by a private address, for example a virtual machine on a laboratory network, differs in two ways. There is no public hostname, so no certificate can be issued and the site is served over plain HTTP; and there is no tunnel. Plain HTTP means credentials cross the network unencrypted, which is acceptable on a closed network and not otherwise.

`DOMAIN`, `BACKEND_CORS_ORIGINS` and `SERVER_HOST` take the address, as `10.0.0.5`, `http://10.0.0.5` and `http://10.0.0.5`. The compose files are the main one, the Traefik file, and `docker-compose.internal.yml`, which replaces the Cloudflare file and tells the frontend build to call the API over HTTP:

```bash
docker compose -f docker-compose.yml -f docker-compose.traefik.yml -f docker-compose.internal.yml up -d --build
```

Everything else on this page applies unchanged, with `http://` in place of `https://` in the addresses. Networks of this kind often allow outbound HTTPS only; the images fetch Debian packages over HTTPS for that reason, and Docker Hub, GitHub, PyPI and the npm registry are HTTPS already.

## First run tasks

Two things have to happen once, in this order, before the platform is usable.

InfluxDB initialises itself from the `INFLUXDB_*` values on first start, and issues a token that the backend needs. Create one for the backend and put it in `.env`:

```bash
matric exec influxdb influx auth create --org "University of Bristol" --all-access --description "mATRIC backend"
```

Copy the token from the output into `INFLUXDB_TOKEN`, then `matric up -d backend agent` so the two containers that use it read the new value. Be careful not to quote the organisation name in `.env`: the quotes become part of the name InfluxDB creates, and nothing will match it afterwards.

Then create the first administrator through the bootstrap endpoint, which locks itself as soon as an administrator exists:

```bash
curl -s -X POST https://demo.matric.uk/api/v1/users/public \
  -H "Content-Type: application/json" \
  -d '{"username":"admin@example.com","password":"a-generated-password","roles":["admin"]}'
```

Everything after that is done through the dashboard or the API reference at `/docs`.

## Updating a deployment

```bash
git pull
matric up -d --build
```

Compose rebuilds only what changed and recreates only the containers whose image or configuration moved. Data lives in named volumes and survives rebuilds.

Two cautions. If a pull would overwrite a file that has been edited on the server, git refuses; the right response is to discard the server's edit and commit the change to the repository properly, never to keep a local fork of the code on the server. And after a pull that changes the API, the dashboard in a browser may hold a cached bundle; the tunnel's cache and the browser's both need a reload.

## Restarting

Bring containers back with `up -d`, not `restart`. The backend and the five subscribers open a connection to RabbitMQ when they start, and `restart` starts everything at once without waiting for the broker to be ready, so they fail and stay failed. `up -d` respects the health ordering:

```bash
matric up -d
```

If the backend is ever serving a 502 through the proxy, this is the usual cause, and `matric up -d --force-recreate backend` is the fix once `mq` shows healthy.
