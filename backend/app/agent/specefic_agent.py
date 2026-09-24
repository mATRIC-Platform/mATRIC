from typing import Any

from base_agent import BaseAgent


class SpecificAgent(BaseAgent):
    def collect_data(self) -> dict[str, Any]:
        # Implement specific data collection logic
        return {
            "ap_id": self.ap_id,
            "geolocation": "sample_location",
            "other_data": "sample_data",
        }


if __name__ == "__main__":
    agent = SpecificAgent()
    agent.run()
