# Operating a deployment

Routine work on a running deployment, with the alias from the [server page](server.md) assumed:

```bash
alias matric='docker compose -f docker-compose.yml -f docker-compose.traefik.yml -f docker-compose.cloudflare.yml'
```

## Checking health

```bash
matric ps
matric logs --tail=100 2>&1 | grep -iE "error|exception|traceback|refused|failed|unauthorized"
```

The first should show every container `Up` and `mq` healthy. The second should print nothing; if it prints something, the container name at the start of each line says where to look, and `matric logs --tail=200 <service>` shows that one in full.

## Where the data is

Three named volumes hold everything that matters: PostgreSQL for users, agents, applications and command history; InfluxDB for telemetry; and RabbitMQ for queued work that has not yet been consumed. `matric down` stops the containers and leaves the volumes; `matric down -v` deletes them, and there is no confirmation.

To back up the databases:

```bash
matric exec db pg_dump -U postgres app > matric-postgres-$(date +%F).sql
matric exec influxdb influx backup /tmp/backup && matric cp influxdb:/tmp/backup ./matric-influx-$(date +%F)
```

## Rotating a secret

Every secret in `.env` can be changed, and each has a consequence:

| Secret | After changing it |
|---|---|
| `JWT_SECRET_KEY` | Every session and every outstanding reset link is invalidated; users log in again. `matric up -d backend` |
| `INFLUXDB_TOKEN` | Create the new token in InfluxDB first, then `matric up -d backend agent`, then delete the old token |
| `POSTGRES_PASSWORD` | Change it inside PostgreSQL as well, since the value in `.env` only initialises a new volume: `matric exec db psql -U postgres -c "ALTER USER postgres PASSWORD 'new';"` then `matric up -d` |
| `RABBITMQ_PASSWORD` | The same principle: `matric exec mq rabbitmqctl change_password <user> <new>` then `matric up -d` |
| `CLOUDFLARE_TUNNEL_TOKEN` | Issue a new token in the Cloudflare dashboard, update `.env`, `matric up -d cloudflared` |

Any secret that has ever been committed to git, pasted into a chat, or shown on a screen should be treated as known and rotated.

## Registering an agent

Agents are registered by an administrator through the API, either in the dashboard or at `/docs`. The identifier and password given at registration are what the agent presents when it starts; they are embedded in the agent's configuration on the access point. There is no unauthenticated route for this.

## Resizing the server

The stack's memory use is steady once running; it is the frontend build that spikes. If builds fail with a heap error, either add swap as described on the server page, or build the images elsewhere and pull them. Resizing the instance is the simplest answer when the provider allows it, and the data volumes are unaffected by a resize.

## Recovering from a bad update

Every change to the platform arrives as a commit, so going back is:

```bash
git log --oneline -5
git checkout <previous commit>
matric up -d --build
```

Data is untouched by this, and once the fault is understood, `git checkout master` and a rebuild return to the current version.