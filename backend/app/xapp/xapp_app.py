#!/usr/bin/env python3
"""
XAPP – Steps 1, 2, and 3 with third-party app auth

Step 1:
  - Authenticate as third-party app:
      POST /api/v1/token?login_type=third_party_app
  - Call:
      POST /api/v1/agent_details/request_all_agents_details
    -> get {"job_number": "..."}
  - Open WebSocket:
      ws://.../api/v1/callback/agent_details/ws/{job_number}
    -> receive list of agents
  - Save to logs/agents_<job_number>.json

Step 2:
  - Read agent_id, agent_start_time, agent_end_time from settings
  - Call:
      POST /api/v1/agent_data/request_agent_data
          ?agent_id=...
          &start_time=...
          &end_time=...
    -> get {"job_number": "..."}
  - Open WebSocket:
      ws://.../api/v1/callback/agent_data/ws/{job_number}
    -> receive that agent's timeseries data
  - Save to logs/agent_data_<agent_id>_<job_number>.json

Step 3:
  - Use settings.agent_id and settings.agent_command
  - Call mATRIC backend:
      POST /api/v1/send_command?agent_id=...&command=...
    (on base_url)
  - Log the response
"""

import asyncio
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
import websockets


CONFIG_FILE_NAME = "xapp_settings.json"


# =========================
# Settings / Config
# =========================

@dataclass
class XAppSettings:
    base_url: str
    websocket_base_url: str

    app_username: str
    app_password: str

    log_dir: Path
    websocket_timeout_seconds: int

    agent_id: str
    agent_start_time: str
    agent_end_time: str

    agent_command: str
    send_command_path: str

    @classmethod
    def from_file(cls, path: Path) -> "XAppSettings":
        if not path.is_file():
            raise FileNotFoundError(f"Settings file not found: {path}")

        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        return cls(
            base_url=data.get("base_url", "http://localhost:8888").rstrip("/"),
            websocket_base_url=data.get(
                "websocket_base_url", "ws://localhost:8888"
            ).rstrip("/"),
            app_username=data.get("app_username", ""),
            app_password=data.get("app_password", ""),
            log_dir=Path(data.get("log_dir", "logs")),
            websocket_timeout_seconds=int(
                data.get("websocket_timeout_seconds", 60)
            ),
            agent_id=data.get("agent_id", "agent1"),
            agent_start_time=data.get(
                "agent_start_time", "2025-11-19T00:00:00Z"
            ),
            agent_end_time=data.get(
                "agent_end_time", "2025-11-19T23:59:59Z"
            ),
            agent_command=data.get("agent_command", "turn-on"),
            send_command_path=data.get("send_command_path", "/api/v1/send_command"),
        )


# =========================
# Core XAPP class
# =========================

class MatricXApp:
    def __init__(self, settings: XAppSettings):
        self.settings = settings
        self.settings.log_dir.mkdir(parents=True, exist_ok=True)

        # Logging
        self.logger = logging.getLogger("matric_xapp")
        self.logger.setLevel(logging.INFO)

        log_file = self.settings.log_dir / "xapp.log"

        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setLevel(logging.INFO)
        fh.setFormatter(
            logging.Formatter(
                "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
            )
        )
        self.logger.addHandler(fh)

        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)
        ch.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
        self.logger.addHandler(ch)

        self.logger.info("MatricXApp initialized with settings: %s", settings)

        # Auth state
        self._access_token: Optional[str] = None

    # ---------- Auth helpers ----------

    def authenticate_app(self) -> str:
        """
        Authenticate as a third-party app and get a JWT access token.

        Endpoint:
          POST /api/v1/token?login_type=third_party_app

        Assumes form data:
          username, password
        """
        if not self.settings.app_username or not self.settings.app_password:
            raise RuntimeError("App username/password must be set in settings.")

        url = f"{self.settings.base_url}/api/v1/token"
        params = {"login_type": "third_party_app"}

        data = {
            "username": self.settings.app_username,
            "password": self.settings.app_password,
        }

        self.logger.info(
            "Authenticating third-party app at %s (login_type=third_party_app)",
            url,
        )

        try:
            resp = requests.post(url, params=params, data=data, timeout=30)
        except requests.RequestException as e:
            self.logger.error("Failed to call token endpoint: %s", e)
            raise

        try:
            resp.raise_for_status()
        except requests.HTTPError as e:
            self.logger.error(
                "Token HTTP error %s: %s", resp.status_code, resp.text[:500]
            )
            raise

        try:
            payload = resp.json()
        except ValueError:
            self.logger.error("Token endpoint returned non-JSON: %s", resp.text)
            raise RuntimeError("Expected JSON from token endpoint")

        access_token = payload.get("access_token")
        token_type = payload.get("token_type", "bearer")

        if not access_token:
            self.logger.error(
                "Token response missing access_token: %s", payload
            )
            raise RuntimeError("Token endpoint did not return access_token")

        if token_type.lower() != "bearer":
            self.logger.warning(
                "Unexpected token_type '%s', proceeding anyway.", token_type
            )

        self._access_token = access_token
        self.logger.info("Successfully obtained access token.")
        return access_token

    def _ensure_token(self) -> str:
        if self._access_token:
            return self._access_token
        return self.authenticate_app()

    # ---------- HTTP helpers ----------

    def _make_headers(self) -> Dict[str, str]:
        token = self._ensure_token()
        headers: Dict[str, str] = {
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
        }
        return headers

    # ===== Step 1: All agents =====

    def request_all_agents_job(self) -> str:
        """
        Step 1a: Call the HTTP endpoint to request all agents.
        Returns the job_number.

        Endpoint:
          POST /api/v1/agent_details/request_all_agents_details
        """
        url = (
            f"{self.settings.base_url}"
            f"/api/v1/agent_details/request_all_agents_details"
        )
        self.logger.info("Requesting all agents job_number from %s", url)

        headers = self._make_headers()

        try:
            resp = requests.post(url, headers=headers, timeout=30)
        except requests.RequestException as e:
            self.logger.error("Failed to call mATRIC endpoint: %s", e)
            raise

        try:
            resp.raise_for_status()
        except requests.HTTPError as e:
            self.logger.error(
                "HTTP error %s: %s", resp.status_code, resp.text[:500]
            )
            raise

        try:
            payload = resp.json()
        except ValueError:
            self.logger.error("Non-JSON response from mATRIC: %s", resp.text)
            raise RuntimeError("Expected JSON from mATRIC")

        job_number = payload.get("job_number")
        if not job_number:
            self.logger.error(
                "mATRIC response missing 'job_number': %s", payload
            )
            raise RuntimeError("mATRIC did not return job_number")

        self.logger.info("Received job_number (all agents): %s", job_number)
        return job_number

    def _build_agent_details_ws_url(self, job_number: str) -> str:
        """
        WebSocket URL for agent_details callback.

        route: /api/v1/callback/agent_details/ws/{job_number}
        """
        return (
            f"{self.settings.websocket_base_url}"
            f"/api/v1/callback/agent_details/ws/{job_number}"
        )

    async def wait_for_agent_list_over_ws(
        self, job_number: str
    ) -> List[Dict[str, Any]]:
        """
        Step 1b: Open WebSocket and wait for the list of agents.
        """
        ws_url = self._build_agent_details_ws_url(job_number)
        self.logger.info("Connecting to WebSocket (all agents): %s", ws_url)

        try:
            async with websockets.connect(ws_url) as websocket:
                self.logger.info(
                    "WebSocket connected for job_number=%s (all agents), waiting for data...",
                    job_number,
                )

                try:
                    message = await asyncio.wait_for(
                        websocket.recv(),
                        timeout=self.settings.websocket_timeout_seconds,
                    )
                except asyncio.TimeoutError:
                    self.logger.error(
                        "Timed out waiting for agent list on WebSocket."
                    )
                    raise

                self.logger.info("Received message from WebSocket (all agents).")

        except Exception as e:
            self.logger.error("WebSocket error (all agents): %s", e)
            raise

        try:
            data = json.loads(message)
        except json.JSONDecodeError:
            self.logger.error("Invalid JSON received (all agents): %s", message)
            raise

        if not isinstance(data, list):
            self.logger.warning(
                "Expected a list of agents, got %s: %s", type(data), data
            )

        self.logger.info("Received %d agents via WebSocket", len(data))
        return data

    def _write_agents_to_file(
        self,
        job_number: str,
        agents: List[Dict[str, Any]],
    ) -> Path:
        """
        Store the agent list into a JSON file.
        """
        file_path = self.settings.log_dir / f"agents_{job_number}.json"
        self.logger.info("Writing agents to %s", file_path)

        with file_path.open("w", encoding="utf-8") as f:
            json.dump(agents, f, indent=2, sort_keys=True)

        return file_path

    async def run_step1_get_agents_via_ws(self) -> None:
        """
        Step 1 orchestrator.
        """
        self.logger.info("Starting Step 1: request agents via WebSocket")

        # Ensure token is valid / obtained
        self._ensure_token()

        job_number = self.request_all_agents_job()
        agents = await self.wait_for_agent_list_over_ws(job_number)
        output_file = self._write_agents_to_file(job_number, agents)

        self.logger.info(
            "Step 1 completed. Got %d agents. Saved to %s",
            len(agents),
            output_file,
        )

    # ===== Step 2: Specific agent data =====

    def request_agent_data_job(
        self,
        agent_id: str,
        start_time: str,
        end_time: str,
    ) -> str:
        """
        Request timeseries data for a specific agent and time window.

        Endpoint:
          POST /api/v1/agent_data/request_agent_data
              ?agent_id=...
              &start_time=...
              &end_time=...

        Returns job_number.
        """
        url = f"{self.settings.base_url}/api/v1/agent_data/request_agent_data"
        params = {
            "agent_id": agent_id,
            "start_time": start_time,
            "end_time": end_time,
        }

        self.logger.info(
            "Requesting agent data job_number from %s with params=%s",
            url,
            params,
        )

        headers = self._make_headers()

        try:
            resp = requests.post(
                url,
                headers=headers,
                params=params,
                timeout=60,
            )
        except requests.RequestException as e:
            self.logger.error("Failed to call agent_data endpoint: %s", e)
            raise

        try:
            resp.raise_for_status()
        except requests.HTTPError as e:
            self.logger.error(
                "Agent data HTTP error %s: %s",
                resp.status_code,
                resp.text[:500],
            )
            raise

        try:
            payload = resp.json()
        except ValueError:
            self.logger.error(
                "Non-JSON response from agent_data endpoint: %s", resp.text
            )
            raise RuntimeError("Expected JSON from agent_data endpoint")

        job_number = payload.get("job_number")
        if not job_number:
            self.logger.error(
                "agent_data response missing 'job_number': %s", payload
            )
            raise RuntimeError("agent_data endpoint did not return job_number")

        self.logger.info(
            "Received job_number (agent data) for agent '%s': %s",
            agent_id,
            job_number,
        )
        return job_number

    def _build_agent_data_ws_url(self, job_number: str) -> str:
        """
        WebSocket URL for agent_data callback.

        route: /api/v1/callback/agent_data/ws/{job_number}
        """
        return (
            f"{self.settings.websocket_base_url}"
            f"/api/v1/callback/agent_data/ws/{job_number}"
        )

    async def wait_for_agent_data_over_ws(
        self,
        job_number: str,
        agent_id: str,
    ) -> Any:
        """
        Open WebSocket and wait for the agent's timeseries data.
        """
        ws_url = self._build_agent_data_ws_url(job_number)
        self.logger.info(
            "Connecting to WebSocket (agent data) for agent '%s': %s",
            agent_id,
            ws_url,
        )

        try:
            async with websockets.connect(ws_url) as websocket:
                self.logger.info(
                    "WebSocket connected for job_number=%s (agent data), waiting for data...",
                    job_number,
                )

                try:
                    message = await asyncio.wait_for(
                        websocket.recv(),
                        timeout=self.settings.websocket_timeout_seconds,
                    )
                except asyncio.TimeoutError:
                    self.logger.error(
                        "Timed out waiting for agent data on WebSocket."
                    )
                    raise

                self.logger.info("Received message from WebSocket (agent data).")

        except Exception as e:
            self.logger.error("WebSocket error (agent data): %s", e)
            raise

        try:
            data = json.loads(message)
        except json.JSONDecodeError:
            self.logger.error(
                "Invalid JSON received (agent data) for agent '%s': %s",
                agent_id,
                message,
            )
            raise

        self.logger.info(
            "Received agent data for '%s' via WebSocket (type=%s).",
            agent_id,
            type(data),
        )
        return data

    def _write_agent_data_to_file(
        self,
        agent_id: str,
        job_number: str,
        data: Any,
    ) -> Path:
        """
        Store the agent timeseries data into a JSON file.
        """
        safe_agent_id = agent_id.replace("/", "_").replace(" ", "_")
        file_path = (
            self.settings.log_dir
            / f"agent_data_{safe_agent_id}_{job_number}.json"
        )
        self.logger.info(
            "Writing agent '%s' data for job_number=%s to %s",
            agent_id,
            job_number,
            file_path,
        )

        with file_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, sort_keys=True)

        return file_path

    async def run_step2_get_agent_data_via_ws(self) -> None:
        """
        Step 2 orchestrator.
        """
        agent_id = self.settings.agent_id
        start_time = self.settings.agent_start_time
        end_time = self.settings.agent_end_time

        self.logger.info(
            "Starting Step 2: request data for agent '%s' from %s to %s",
            agent_id,
            start_time,
            end_time,
        )

        # Ensure token is valid / obtained
        self._ensure_token()

        job_number = self.request_agent_data_job(
            agent_id=agent_id,
            start_time=start_time,
            end_time=end_time,
        )
        data = await self.wait_for_agent_data_over_ws(job_number, agent_id)
        output_file = self._write_agent_data_to_file(agent_id, job_number, data)

        self.logger.info(
            "Step 2 completed. Agent '%s' data saved to %s",
            agent_id,
            output_file,
        )

    # ===== Step 3: send command via /api/v1/send_command =====

    def run_step3_send_command(self) -> None:
        """
        Step 3:
          - Use settings.agent_id and settings.agent_command
          - Call:
              POST {base_url}{send_command_path}?agent_id=...&command=...
        """
        agent_id = self.settings.agent_id
        command = self.settings.agent_command

        url = f"{self.settings.base_url}{self.settings.send_command_path}"
        params = {
            "agent_id": agent_id,
            "command": command,
        }

        self.logger.info(
            "Starting Step 3: send command '%s' to agent '%s' via %s with params=%s",
            command,
            agent_id,
            url,
            params,
        )

        headers = self._make_headers()

        try:
            resp = requests.post(url, headers=headers, params=params, timeout=30)
            resp.raise_for_status()
        except requests.RequestException as e:
            self.logger.error(
                "Failed to send command '%s' to agent '%s': %s",
                command,
                agent_id,
                e,
            )
            raise

        body_preview = resp.text[:500]
        self.logger.info(
            "Command '%s' sent to agent '%s'. Response [%s]: %s",
            command,
            agent_id,
            resp.status_code,
            body_preview,
        )


# =========================
# Entrypoint
# =========================

async def _main_async() -> None:
    config_path = Path.cwd() / CONFIG_FILE_NAME
    settings = XAppSettings.from_file(config_path)
    app = MatricXApp(settings)

    # Step 1: get all agents
    await app.run_step1_get_agents_via_ws()

    # Step 2: get specific agent data
    await app.run_step2_get_agent_data_via_ws()

    # Step 3: send command via /api/v1/send_command
    app.run_step3_send_command()


def main() -> None:
    asyncio.run(_main_async())


if __name__ == "__main__":
    main()
