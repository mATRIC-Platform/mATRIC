# Email

The platform sends one kind of email: the password reset link. Everything about it is configured through the `SMTP_*` and `EMAILS_*` values in `.env`, and it is described here separately because it is the part of a deployment most often left half done.

## What is sent

When a user asks to recover their password, the backend issues a signed token valid for thirty minutes and sends a message to the address given containing a link of the form `SERVER_HOST/reset-password?token=...`. The response to the request is the same whether or not the address exists, so the endpoint cannot be used to discover accounts. The token carries a fingerprint of the current password hash, so it stops working the moment the password changes, which also means each link can be used once.

`SERVER_HOST` must therefore be the public origin of the site, scheme included, or the link in the email points somewhere the user cannot reach.

## Configuration

| Variable | Meaning |
|---|---|
| `SMTP_HOST` | The mail server. Empty disables sending, and the backend logs the message it would have sent instead. |
| `SMTP_PORT` | 587 for STARTTLS, 465 for implicit TLS, 25 for plain |
| `SMTP_USER`, `SMTP_PASSWORD` | Credentials, if the server needs them |
| `SMTP_TLS` | `True` to negotiate STARTTLS on connection |
| `SMTP_SSL` | `True` to connect over TLS from the start; not combined with `SMTP_TLS` |
| `EMAILS_FROM_EMAIL` | The sender address |
| `EMAILS_FROM_NAME` | The sender name, `mATRIC` by default |

The backend reads these when it starts, so after changing them:

```bash
matric up -d backend
```

## Sending failures

Email never breaks a request. If the mail server refuses the connection or the message, the backend logs the failure and the recovery endpoint still returns its neutral response, so the user sees no error. That is deliberate, since the alternative reveals to an attacker which addresses have accounts, but it means a misconfigured mail server is silent from the outside. Check the backend log after the first test:

```bash
matric logs --tail=50 backend | grep -i mail
```

## Testing without a mail server

The development stack includes Mailcatcher, which accepts any message on port 1025 and shows it in a web interface on port 1080. On a deployment it can be run as a temporary container on the compose network while the real mail server is being arranged, with `SMTP_HOST=mailcatcher` and `SMTP_PORT=1025`, and viewed through an SSH tunnel to port 1080. It should be removed once real email works, since it accepts and stores every message sent to it.