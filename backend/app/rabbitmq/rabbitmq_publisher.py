import json
import logging

import pika
from pika.adapters.blocking_connection import BlockingChannel

from app.config import settings
from app.rabbitmq.rabbitmq_connection import RabbitMQConnectionManager

logger = logging.getLogger(__name__)


class RabbitMQPublisher:
    """Publishes messages to a direct exchange.

    The broker connection is opened on first use rather than when the
    publisher is constructed. Route modules construct a publisher when they are
    imported, so connecting there would make the application unable to start
    before the broker is ready, and unable to recover if the broker restarts.
    Connecting lazily, and reconnecting when the channel has closed, removes
    both problems.
    """

    def __init__(self, exchange: str = "default_exchange"):
        self.exchange = exchange
        self.connection_manager = RabbitMQConnectionManager(
            host=settings.rabbitmq_host,
            port=settings.rabbitmq_port,
            username=settings.rabbitmq_user,
            password=settings.rabbitmq_password,
            vhost=settings.rabbitmq_vhost,
        )
        self.connection: pika.BlockingConnection | None = None
        self.channel: BlockingChannel | None = None

    def _ensure_channel(self) -> BlockingChannel:
        """Open the connection and channel if they are missing or closed, and
        return the channel that is ready to publish on."""
        if self.channel is not None and not self.channel.is_closed:
            return self.channel
        self.connection = self.connection_manager.get_connection()
        if not self.connection:
            raise RuntimeError("RabbitMQ connection could not be established")
        self.channel = self.connection.channel()
        if not self.channel:
            raise RuntimeError("RabbitMQ channel could not be created")
        self.channel.exchange_declare(
            exchange=self.exchange, exchange_type="direct", durable=True
        )
        logger.info("RabbitMQ channel ready on exchange '%s'.", self.exchange)
        return self.channel

    def publish(self, routing_key: str, message: dict):
        """Publish a message, opening or reopening the channel as needed.

        :param routing_key: The queue or topic name.
        :param message: The message payload as a dictionary.
        """
        if not isinstance(message, dict):
            raise ValueError("Message must be a dictionary")
        try:
            channel = self._ensure_channel()
            channel.basic_publish(
                exchange=self.exchange,
                routing_key=routing_key,
                body=json.dumps(message),
                properties=pika.BasicProperties(
                    content_type="application/json", delivery_mode=2
                ),
            )
            logger.info(
                "Published to '%s' with routing key '%s'.", self.exchange, routing_key
            )
        except Exception as e:
            # Drop the channel so the next call reconnects rather than reusing a dead one.
            self.channel = None
            logger.error("Failed to publish message: %s", e)
            raise
