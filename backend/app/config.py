from pydantic import EmailStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    app_name: str = "mATRIC"
    admin_email: EmailStr

    # PostGres Database settings
    postgres_username: str
    postgres_password: str
    postgres_host: str
    postgres_port: int
    postgres_name: str

    # JWT settings
    jwt_secret_key: str

    @field_validator("jwt_secret_key")
    @classmethod
    def _jwt_secret_key_is_long_enough(cls, value: str) -> str:
        # HS256 needs at least 32 bytes of key to be worth having. Refusing to
        # start is better than warning on every request.
        if len(value.encode()) < 32:
            raise ValueError(
                "JWT_SECRET_KEY must be at least 32 bytes; generate one with secrets.token_urlsafe(32)"
            )
        return value

    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # CORS settings
    # Comma separated list of origins allowed to call the API from a browser.
    # Empty means none, which is the safe default when the frontend is served
    # from the same host as the API.
    backend_cors_origins: str = ""

    # Influxdb settings
    influxdb_url: str = "http://localhost:8086"  # Adjust to your InfluxDB URL
    influxdb_org: str = "University of Bristol"
    # Issued by InfluxDB after first run and supplied through the environment.
    influxdb_token: str = ""
    influxdb_bucket: str = "MatchingServices"

    # Email settings. When smtp_host is empty, email sending is disabled and
    # outgoing messages are logged instead, which keeps development safe.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_tls: bool = True
    smtp_ssl: bool = False
    emails_from_email: str = "noreply@matric.uk"
    emails_from_name: str = "mATRIC"

    # Public base URL of the frontend, used to build links in outgoing email
    server_host: str = "http://localhost"

    # Shared secret the subscribers present when posting results to the
    # callback endpoints. Empty means callbacks are refused.
    callback_token: str = ""

    # Accounts older than this many days can no longer log in, unless they hold
    # the admin role. Zero disables the check. A deployment that wants annual
    # renewal sets 365 in its environment; nothing else needs to change.
    account_expiry_days: int = 0

    # Rabbit MQ settings
    rabbitmq_host: str
    rabbitmq_port: int
    rabbitmq_vhost: str
    rabbitmq_queue: str
    rabbitmq_user: str
    rabbitmq_password: str


settings = Settings()
