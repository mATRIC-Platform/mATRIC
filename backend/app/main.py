from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.security import OAuth2PasswordBearer

from app.config import settings
from app.routes import agent, agent_update, emulator, third_party_apps, token, users
from app.routes.agent_data import router as agent_data_router
from app.routes.agent_data_callback import router as agent_data_callback_router
from app.routes.agent_details import router as agent_details_router
from app.routes.agent_details_callback import router as agent_details_callback_router
from app.routes.emulator_callback import router as emulator_callback_router
from app.routes.metrics import router as metrics_router
from app.routes.send_command import router as send_command_router

API_DESCRIPTION = """
mATRIC is an open source Multi Access Technology Intelligent Controller for all wired and wireless access points, including but not limited to 5G, WiFi and LiFi. It provides real time
monitoring, analytics and closed loop control across all of them under a
single management framework. This API is the interface to the platform for
three kinds of caller, each authenticating through the same token endpoint
with its own login type.

**Users** manage the platform. Administrators register agents and third party
applications, and manage user accounts. Anyone may register through the public
signup endpoint and receives a standard user role.

**Agents** run on access points. Each agent authenticates, onboards itself with
its configuration and geolocation, and then posts telemetry on a regular
schedule.

**Third party applications** consume the platform. They request the details of
active agents, retrieve historical data for a chosen agent and time range, and
send commands back to the network. Results and subscribed data streams return
through callback endpoints identified by a job number.

Every call except authentication and public registration requires a bearer
token in the Authorization header.
"""


# The OpenAPI document lives under /api so that a deployment which routes only
# /api, /docs and /redoc to the backend, as the Cloudflare tunnel does, serves
# the API reference correctly. Swagger and ReDoc read the address from here.
app = FastAPI(openapi_url="/api/v1/openapi.json")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def custom_openapi() -> dict[str, Any]:
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title="mATRIC API",
        version="1.0.0",
        summary="REST API for the Multi Access Technology Intelligent Controller",
        description=API_DESCRIPTION,
        routes=app.routes,
        license_info={
            "name": "BSD 3 Clause Licence",
            "url": "https://github.com/mATRIC-Platform/mATRIC/blob/master/LICENSE",
        },
        contact={
            "name": "Smart Internet Lab, University of Bristol",
            "email": "info@matric.uk",
            "url": "https://www.bristol.ac.uk/engineering/research/smart/",
        },
    )
    openapi_schema["components"]["securitySchemes"] = {
        "CallbackToken": {
            "type": "apiKey",
            "in": "header",
            "name": "X-Callback-Token",
            "description": "Shared secret presented by the platform's own subscribers when posting a result to a callback endpoint. Set as CALLBACK_TOKEN in the environment.",
        },
        "BearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"},
    }
    openapi_schema["security"] = [{"BearerAuth": []}]
    app.openapi_schema = openapi_schema
    return app.openapi_schema


# FastAPI documents replacing the method on the instance; mypy flags it.
app.openapi = custom_openapi  # type: ignore[method-assign]

# Browser origins allowed to call the API come from BACKEND_CORS_ORIGINS as a
# comma separated list. An empty setting allows none, which is correct when the
# frontend is served from the same host as the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.backend_cors_origins.split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the routers from the routes folder
app.include_router(token.router, prefix="/api/v1/token", tags=["token"])
app.include_router(users.router, prefix="/api/v1/users", tags=["users"])
app.include_router(agent.router, prefix="/api/v1/agents", tags=["agents"])
app.include_router(
    third_party_apps.router,
    prefix="/api/v1/third_party_apps",
    tags=["third_party_apps"],
)
app.include_router(
    agent_update.router, prefix="/api/v1/agent_update", tags=["agent_update"]
)
app.include_router(
    agent_details_router, prefix="/api/v1/agent_details", tags=["agent_details"]
)
app.include_router(agent_data_router, prefix="/api/v1/agent_data", tags=["agent_data"])
app.include_router(
    send_command_router, prefix="/api/v1/send_command", tags=["send_command"]
)
app.include_router(emulator.router, prefix="/api/v1/emulator", tags=["emulator"])
app.include_router(metrics_router, prefix="/api/v1/metrics", tags=["metrics"])
# Include the callback routers
app.include_router(
    agent_data_callback_router,
    prefix="/api/v1/callback/agent_data",
    tags=["agent_data_callback"],
)
app.include_router(
    agent_details_callback_router,
    prefix="/api/v1/callback/agent_details",
    tags=["agent_details_callback"],
)
app.include_router(
    emulator_callback_router,
    prefix="/api/v1/callback/emulator",
    tags=["emulator_callback"],
)
