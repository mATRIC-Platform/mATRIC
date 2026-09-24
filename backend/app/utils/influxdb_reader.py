# /utils/influxdb_reader.py

import logging
import re

from influxdb_client import InfluxDBClient

from app.config import settings

# The Flux query below is assembled from caller supplied values. Anything used
# in it is checked against these patterns first, so that a crafted identifier
# or time value cannot change the shape of the query. Identifiers are letters,
# digits, underscores and hyphens; times are RFC3339 or Flux duration text.
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+$")
_SAFE_TIME = re.compile(r"^[0-9A-Za-z:.+-]+$")


class InfluxDBReader:
    def __init__(self):
        # Initialize the InfluxDB client
        self.client = InfluxDBClient(
            url=settings.influxdb_url,
            token=settings.influxdb_token,
            org=settings.influxdb_org,
        )
        self.bucket = settings.influxdb_bucket
        self.logger = logging.getLogger(__name__)

    def query_agent_data(self, agent_id: str, start_time: str, end_time: str):
        """
        Query InfluxDB for data from a specific agent between the start_time and end_time.

        Args:
        - agent_id: The ID of the agent whose data is being requested.
        - start_time: The start of the time range (ISO format).
        - end_time: The end of the time range (ISO format).

        Returns:
        - agent_data: The queried data from InfluxDB.
        """
        if not _SAFE_ID.match(agent_id):
            raise ValueError("invalid agent_id")
        if not (_SAFE_TIME.match(str(start_time)) and _SAFE_TIME.match(str(end_time))):
            raise ValueError("invalid time range")

        # Dynamically construct the measurement name
        measurement = f"agent/{agent_id}/data"

        query = (
            f'from(bucket: "{self.bucket}") '
            f"|> range(start: {start_time}, stop: {end_time}) "
            f'|> filter(fn: (r) => r["_measurement"] == "{measurement}")'
        )

        try:
            query_api = self.client.query_api()
            result = query_api.query(org=settings.influxdb_org, query=query)

            # Process the result into a more readable format
            agent_data = []
            for table in result:
                for record in table.records:
                    agent_data.append(
                        {
                            "time": record.get_time(),
                            "field": record.get_field(),
                            "value": record.get_value(),
                        }
                    )
            return agent_data

        except Exception as e:
            self.logger.error(f"Error querying InfluxDB for agent {agent_id}: {e}")
            raise

    def close(self):
        """
        Close the InfluxDB client connection.
        """
        self.client.close()
