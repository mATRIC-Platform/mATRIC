# Troubleshooting

This page collects the responses and failures users, experimenters and researchers actually meet, what each one means, and what to do about it. It covers the public demonstration at `demo.matric.uk`, the API, and a stack you are running yourself.

## Error 1015 on the demonstration

If a request to `demo.matric.uk` comes back with **error 1015**, usually rendered as a Cloudflare page saying you are being rate limited, the request never reached mATRIC. The demonstration sits behind Cloudflare, which counts requests and refuses them at the edge once a client exceeds the permitted rate.

This is a property of the demonstration rather than of the platform. `demo.matric.uk` is a shared instance provided so that users, experimenters and researchers can try mATRIC without deploying it, and the limit exists so that one enthusiastic client cannot make it unusable for everyone else. A deployment you run yourself has no such limit unless you configure one.

What to do:

- **Wait, then continue.** The limit is applied over a window, so the block clears on its own after a short pause. Retrying immediately and repeatedly extends the problem rather than resolving it.
- **Slow the caller down.** A script polling in a tight loop is the usual cause. Poll at the rate your application genuinely needs, and prefer the subscription path over repeated requests, since holding a socket open costs one request rather than one per result.
- **Back off when you see it.** Any client that will run unattended should treat 1015 as a signal to pause and retry later, rather than as a failure to be repeated.
- **Deploy your own instance for real work.** Sustained testing, load testing and integration work belong on your own stack, where the only limits are the ones you set. The [local development guide](../get-started/run-locally.md) has you running in minutes.

Note that 1015 will not appear in the API reference or in any mATRIC response schema, because the platform never produced it. If you are debugging a client, that distinction matters: the request was refused before authentication, so no token, permission or payload of yours can have caused it.

## API responses

**401 Unauthorized.** No token was presented, the token has expired, or it cannot be validated. Tokens are issued at the token endpoint and carry an expiry; a client that runs longer than that lifetime must authenticate again. An agent handles this for you by refreshing before the token lapses.

**403 Forbidden.** The token is valid but the caller may not do this. Listing users requires the administrator role, so a standard user receives 403 there. The bootstrap endpoint also returns 403 once an administrator exists, saying that initial setup is complete, which is the endpoint locking itself as designed rather than a fault.

**404 Not Found.** Either the path does not exist, or the thing named does not. A command sent to an unknown agent identifier returns 404 with the identifier quoted. If a whole area of the API appears to 404, check that the path carries the `/api/v1` prefix.

**409 Conflict.** A command was refused because another command was sent to the same agent within the cooldown period. This is the conflict resolution layer working, and applications should treat it as a normal outcome: either retry after the cooldown or abandon the instruction because the reasoning behind it has gone stale. See [commands and conflict resolution](conflict-resolution.md).

**422 Unprocessable Entity.** The request body or query parameters failed validation, and the response names the field and the reason. A common instance is a username that is not a valid email address, since the platform validates the format.

**400 Bad Request on a password reset.** The reset token is invalid or expired. Reset tokens last thirty minutes and become invalid the moment the password changes, so a token that has already been used, or one from an earlier email after a later reset, is refused. Request a fresh reset email. The response is deliberately identical for every cause, so it will not tell you which applied.

**A 200 response does not always mean the work is done.** Updates and commands are queued rather than performed inline, so a successful response means the platform accepted and queued the request. Where an outcome exists, it arrives through the callback path.

## The dashboard shows no data

The dashboard charts whatever the API returns for the chosen agent and window, so an empty chart means nothing was returned rather than that charting failed.

Check in this order: that something is actually posting telemetry, whether an agent on real hardware or the emulator; that the window is wide enough, since a narrow window over a quiet period is legitimately empty; and that the agent you selected is the one posting. If a field appears in InfluxDB but not on the chart, the API did not return that field for that window, so check the response before suspecting the chart.

A field that arrived with the wrong type is the subtler cause. A number sent as a string is stored as a string and will not chart, and the fix is in the agent that sent it rather than anywhere in the platform.

## A stack you are running yourself

**Traefik returns a bare 404 for everything.** The proxy is running but has no route matching the hostname. Check `DOMAIN` in `.env`. If the proxy log repeats a failure to retrieve information from the Docker daemon, the proxy cannot see the containers at all, which happens when a pinned Traefik version is older than the Docker daemon it is talking to.

**RabbitMQ is reported unhealthy on startup.** It takes around twenty seconds to become ready, and on a loaded machine the health check can give up first. Everything that depends on it will be waiting. Bring the stack up again once the machine is quiet.

**Compose reports that it cannot pull `backend:latest`.** On a first build the image does not exist yet, and Compose tries to pull it while simultaneously building it. Once the build finishes, every service that shares the image starts normally.

**The frontend build fails with a JavaScript heap error.** The production build needs roughly three gigabytes available to Node. Give Docker more memory, or build with nothing else running.

**Pulls fail with a credentials error under WSL.** The Docker configuration is pointing at a Windows credential helper the Linux shell cannot run. Remove the `credsStore` entry from `~/.docker/config.json`; public images need no credentials.

**A change to `.env` has no effect.** A restart reuses the existing container with the environment it already had. Use `docker compose up -d`, which recreates it. A change to `VITE_API_URL` needs more than that, because it is baked into the frontend bundle at build time and requires a rebuild.

**Password reset emails never arrive.** With `SMTP_HOST` empty, sending is disabled by design and messages are written to the backend log instead. Locally, Mailcatcher at `http://localhost:1080` holds everything the platform sends. On a deployment, check that the mail settings are present and that `SERVER_HOST` is the public address, since the reset link is built from it.

## Reading the logs

Almost every question above is settled faster by the logs than by guesswork.

```bash
docker compose ps
docker compose logs -f backend
```

`ps` shows what is running and what is unhealthy; the service name for the logs comes from that list. For a queued operation, remember that the work happens in a subscriber, so the interesting log line may be in `agent_data`, `agent_details`, `agent_command` or `agent` rather than in the backend.

If none of this resolves the problem, open an issue with the steps to reproduce it, what you expected, what happened, and the relevant log output.