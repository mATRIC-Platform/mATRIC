# Users, roles and authentication

Three kinds of caller use the API, and each authenticates differently, but all three receive the same kind of token and present it the same way.

## The three callers

| Caller | Authenticates with | `login_type` | Typical use |
|---|---|---|---|
| User | Email address and password | `user` | The dashboard; administration |
| Agent | Identifier and password issued at registration | `agent` | Posting telemetry |
| Third party application | Name and API key | `third_party_app` | Reading data, sending commands, xApps |

All three exchange their credentials at `POST /api/v1/token/` and receive a signed token valid for sixty minutes, sent on every subsequent request as `Authorization: Bearer <token>`. The token carries a scope naming the kind of caller, and each endpoint declares which kinds it accepts. There is no refresh endpoint; a caller obtains a new token before the old one expires.

## Users and roles

A user has one or more roles. Two exist: `user`, which every account has, and `admin`. The difference is what an account may change rather than what it may see:

| Action | `user` | `admin` |
|---|---|---|
| View the dashboard, agents, metrics and map | Yes | Yes |
| Send commands, run the emulator | Yes | Yes |
| View their own account and change their password | Yes | Yes |
| List all users | No | Yes |
| Create users, change roles, delete users | No | Yes |
| Register, change and delete agents | No | Yes |
| Register, change and delete applications | No | Yes |

Roles are stored with the account and read from the token on each request.

## How accounts come to exist

**The first administrator** is created through `POST /api/v1/users/public`, which needs no authentication and accepts a roles list. It is the bootstrap for a fresh deployment, and it locks itself the moment any account with the `admin` role exists, after which it returns 403 permanently. The [deployment page](deploy/server.md) shows the call.

**Further administrators** are created by an existing administrator through `POST /api/v1/users/`, or by changing an existing account's roles.

**Ordinary users** may register themselves through `POST /api/v1/users/signup` and the dashboard's sign up page. Registration always assigns the `user` role and ignores any roles in the request, so self registration can never produce an administrator.

Registration records who the person is: first name, last name, country, and optionally a phone number and an organisation, alongside the email address that serves as the username. A user may amend those details afterwards through `PATCH /api/v1/users/me`, and change their password through `PATCH /api/v1/users/me/password` by giving the current one. The address and the roles cannot be changed that way.

## Disabling and expiry

Nothing removes an account except an administrator deleting it. Two things stop one from logging in while leaving it and its data intact.

An administrator may disable an account, `PUT /api/v1/users/{username}` with `is_active` false, and enable it again the same way. A disabled account is refused at login with a message saying so.

A deployment may also require accounts to be renewed. When `ACCOUNT_EXPIRY_DAYS` is set, an account older than that many days is refused at login with a message asking the holder to contact the project. An administrator renews it with `PUT /api/v1/users/{username}` and `renew` true, which restarts its age. Administrators themselves never expire, so a deployment cannot lock itself out. The setting is off by default and off for local work.

## Passwords

Passwords are stored as bcrypt hashes and never returned by any endpoint. The minimum length is eight characters, enforced on registration and on reset.

Recovery is by email. `POST /api/v1/users/password-recovery` with an address always returns the same response whether or not the address has an account, so it cannot be used to discover accounts. If it does, the user receives a link carrying a token that expires in thirty minutes and is bound to the current password hash, so it works once and stops working the moment the password changes. `POST /api/v1/users/reset-password` with the token and a new password completes the process. Sending requires a configured mail server, described on the [email page](deploy/email.md).

## Agents

An agent's credentials are issued by the administrator who registers it and embedded in the agent's configuration. The first successful authentication marks the agent as onboarded, which is how the platform distinguishes a registered agent from one that has actually started. An agent token is accepted only by the telemetry endpoint; an agent cannot read other agents' data or send commands.

## Applications

An application's key is chosen by the administrator at registration. Its token is accepted by the data request, command and emulator endpoints, and refused by the dashboard's metrics endpoints and by all administration. The [integration guide](guides/integrate-an-application.md) covers the calls in detail.

## Tokens

Tokens are signed with `JWT_SECRET_KEY` using HS256 and verified by signature alone, without a database lookup, which is why revoking an account or changing a key does not end tokens already issued; they expire on their own within sixty minutes. Changing `JWT_SECRET_KEY` invalidates every token at once, which is the emergency lever if a token is known to have leaked. The key must be at least thirty two bytes.
