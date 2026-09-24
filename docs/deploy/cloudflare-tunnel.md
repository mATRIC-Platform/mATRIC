# The Cloudflare tunnel

Traffic reaches the server through a Cloudflare tunnel rather than through open ports. A `cloudflared` container inside the stack holds an outbound connection to Cloudflare, and Cloudflare routes requests for the public hostname down that connection. The server needs no inbound firewall rules, no certificate management, and no public IP address of its own, and Cloudflare provides TLS, caching and rate limiting in front of it.

## How it is wired

`docker-compose.cloudflare.yml` adds one service, `cloudflared`, which runs `tunnel run` with the token from `CLOUDFLARE_TUNNEL_TOKEN`. It shares the compose network with the other containers, so it can reach them by service name.

The tunnel's configuration lives in the Cloudflare dashboard, not in the repository. It maps paths on the public hostname to services on the compose network:

| Public path | Routed to |
|---|---|
| `/api` | `backend`, port 80 |
| `/docs` | `backend`, port 80 |
| `/redoc` | `backend`, port 80 |
| `/openapi.json` | `backend`, port 80 |
| everything else | `frontend`, port 80 |

The frontend and the API therefore share one origin, which is why `BACKEND_CORS_ORIGINS` can be left empty on this layout.

Because nothing reaches the containers except through the tunnel, `docker-compose.cloudflare.yml` also removes the host ports that the base file publishes for the backend and InfluxDB. A tunnelled server therefore listens on no application ports at all, and its security group needs to allow inbound SSH from the administrator's address and nothing else.

## Setting one up

The tunnel is created in the Cloudflare dashboard under Zero Trust, Networks, Tunnels. Creating it produces a token, which goes into `.env` as `CLOUDFLARE_TUNNEL_TOKEN`. The public hostname and the path routes above are then added under the tunnel's Public Hostname tab, with each service address written as `http://backend:80` or `http://frontend:80`.

DNS for the hostname is created by the dashboard when the public hostname is added. It is a proxied record, which means the hostname resolves to Cloudflare rather than to the server; anything that needs the server directly, such as SSH, must use the server's IP address rather than the domain.

## Caching

Cloudflare caches responses from the frontend, and the default cache lifetime is long enough that a deployment's new bundle can be invisible to visitors for hours. After a deployment that changes the frontend, purge the cache for the zone in the Cloudflare dashboard under Caching, or purge the specific hostname.

The API is not cached, since its responses carry authentication and vary by caller.

## Rate limiting

Cloudflare applies a rate limit to the public hostname. A client that exceeds it receives error 1015, an HTML page rather than an API response, until the window resets. The dashboard polls the metrics endpoints once a second while the live chart is running, which is within the limit for one user but can trip it when several dashboards are open on the same connection. The [troubleshooting page](../concepts/troubleshooting.md) describes what a client sees.
