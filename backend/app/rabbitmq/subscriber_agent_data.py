from dotenv import load_dotenv

load_dotenv()

import logging
from datetime import datetime

from app.rabbitmq.consumer import RabbitMQConsumer
from app.utils.influxdb_reader import InfluxDBReader
from app.utils.http_callback import send_callback

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# HTTP callback URL (FastAPI side)
# router for this is mounted under /api/v1/callback/agent_data
CALLBACK_URL = "http://backend/api/v1/callback/agent_data"


class SubscriberAgentData:
    def __init__(self):
        self.logger = logging.getLogger(__name__)

        # Initialize RabbitMQ consumer and InfluxDB reader
        self.rabbitmq_consumer = RabbitMQConsumer(queue_name="agent_data")
        self.influxdb_reader = InfluxDBReader()

    def process_message(self, message):
        """
        Process the incoming message from RabbitMQ and query InfluxDB for agent data.
        """
        try:
            self.logger.info(f"Received message: {message}")

            job_number = message.get("job_number")
            task_details = message.get("data", {})
            agent_id = task_details.get("agent_id")
            start_time = task_details.get("start_time")
            end_time = task_details.get("end_time")

            self.logger.info(
                f"Processing task for job_number={job_number}, agent_id={agent_id}, "
                f"start_time={start_time}, end_time={end_time}"
            )

            # Query InfluxDB for agent data
            agent_data = self.influxdb_reader.query_agent_data(
                agent_id, start_time, end_time
            )
            self.logger.info(f"Fetched agent data (raw): {agent_data}")

            # Serialize datetime objects in the data
            def serialize_data(record):
                return {
                    key: (
                        value.isoformat() if isinstance(value, datetime) else value
                    )
                    for key, value in record.items()
                }

            serialized_data = [serialize_data(record) for record in agent_data]
            self.logger.info(f"Serialized agent data: {serialized_data}")

            # Send via HTTP callback to FastAPI, which will push to WebSocket
            self.logger.info(
                f"Sending agent data for job_number={job_number} to callback {CALLBACK_URL}"
            )
            resp = send_callback(job_number, CALLBACK_URL, serialized_data)

            if resp is None:
                self.logger.error(
                    f"HTTP callback failed for job_number={job_number}"
                )
            else:
                self.logger.info(
                    f"HTTP callback succeeded for job_number={job_number}: {resp}"
                )

        except Exception as e:
            self.logger.error(f"Error processing message: {e}")

    def run(self):
        """
        Run the subscriber to continuously listen for messages from RabbitMQ.
        """
        try:
            self.logger.info("Starting RabbitMQ consumer for agent_data...")
            self.rabbitmq_consumer.consume(self.process_message)
        except KeyboardInterrupt:
            self.logger.info("Shutting down RabbitMQ consumer...")
        finally:
            self.rabbitmq_consumer.stop()


if __name__ == "__main__":
    subscriber = SubscriberAgentData()
    subscriber.run()
