class Settings:
    # Every value here is a placeholder. An agent is given its identifier and
    # password by the administrator who registers it, and those go in a copy
    # of this file on the access point, never in the repository.
    ap_id: str = ""
    token_url: str = "http://127.0.0.1:8000/token"
    agent_password: str = ""
    update_url: str = ""
    update_interval: int = 10  # Time in seconds
    token_refresh_threshold: int = 30  # Time in seconds before token expiry to refresh


settings = Settings()
