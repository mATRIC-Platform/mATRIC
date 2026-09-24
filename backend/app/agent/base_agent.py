import logging
import time
from datetime import datetime, timedelta
from typing import Any

import requests
from settings import settings

logger = logging.getLogger(__name__)


class BaseAgent:
    def __init__(self):
        self.ap_id = settings.ap_id
        self.agent_password = settings.agent_password
        self.token_url = settings.token_url
        self.update_url = settings.update_url
        self.update_interval = settings.update_interval
        self.token_refresh_threshold = settings.token_refresh_threshold
        self.token = None
        self.token_expiry = None

    def authenticate(self) -> None:
        try:
            response = requests.post(
                self.token_url,
                params={"login_type": "agent"},
                data={"username": self.ap_id, "password": self.agent_password},
            )
            response.raise_for_status()
            response_data = response.json()
            self.token = response.json()["access_token"]
            # Using the expires_in value from the response to set the token expiry time
            self.token_expiry = datetime.utcnow() + timedelta(
                seconds=int(response_data["expires_in"])
            )
        except Exception as e:
            logger.warning("Agent operation failed: %s", e)

    def refresh_token_if_needed(self) -> None:
        try:
            if self.token_expiry is None:
                self.authenticate()

            time_remaining = (self.token_expiry - datetime.utcnow()).total_seconds()
            if (
                self.token_expiry
                and (self.token_expiry - datetime.utcnow()).total_seconds()
                < self.token_refresh_threshold
            ):
                self.authenticate()

            if (
                self.token_expiry
                and (self.token_expiry - datetime.utcnow()).total_seconds()
                < settings.token_refresh_threshold
            ):
                self.authenticate()
        except Exception as e:
            logger.warning("Agent operation failed: %s", e)

    def send_data(self, data: dict[str, Any]) -> None:
        try:
            self.refresh_token_if_needed()
            headers = {
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            }

            payload = {"ap_id": self.ap_id, "payload": data}

            response = requests.post(self.update_url, json=payload, headers=headers)
            if response.status_code != 200:
                logger.warning(
                    "Update refused with status %s: %s",
                    response.status_code,
                    response.text[:200],
                )

        except Exception as e:
            logger.warning("Agent operation failed: %s", e)

    def collect_data(self) -> dict[str, Any]:
        raise NotImplementedError("Subclasses should implement this method")
        # try:
        # data1 = self.get_data1()
        # data2 = self.get_data2()

        # return {
        # "Timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        # "Data1": data1,
        # "Data2": data2
        # }
        # except Exception as e:
        # print(f"Error in collect_data: {e}")
        # return {}

    def run(self) -> None:
        try:
            self.authenticate()
            while True:
                data = self.collect_data()
                self.send_data(data)
                time.sleep(self.update_interval)
        except Exception as e:
            logger.warning("Agent operation failed: %s", e)


if __name__ == "__main__":
    BaseAgent().run()
