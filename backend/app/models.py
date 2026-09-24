import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# SQLAlchemy Models
class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False,
    )
    username: Mapped[str] = mapped_column(
        String, unique=True, index=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    roles: Mapped[str] = mapped_column(String, nullable=False)
    first_name: Mapped[str | None] = mapped_column(String, nullable=True)
    last_name: Mapped[str | None] = mapped_column(String, nullable=True)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)
    organisation: Mapped[str | None] = mapped_column(String, nullable=True)
    country: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=datetime.utcnow
    )
    # An administrator may disable an account without deleting it; nothing is
    # ever removed by expiry or by disabling, only the ability to log in.
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    def __repr__(self) -> str:
        return f"<User(username={self.username}, roles={self.roles})>"


class Agents(Base):
    __tablename__ = "agents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False,
    )
    ap_id: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    configuration: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    onboard: Mapped[bool] = mapped_column(Boolean, default=False, nullable=True)
    emulator_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    commands: Mapped[list["AgentCommand"]] = relationship(back_populates="agent")

    def __repr__(self) -> str:
        return f"<Agent(ap_id={self.ap_id}, onboard={self.onboard})>"


class ThirdPartyApps(Base):
    __tablename__ = "third_party_apps"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False,
    )
    app_name: Mapped[str] = mapped_column(
        String, unique=True, index=True, nullable=False
    )
    api_key: Mapped[str] = mapped_column(String, nullable=False)
    permissions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    def __repr__(self) -> str:
        return f"<ThirdPartyApp(app_name={self.app_name})>"


# Command Model
class AgentCommand(Base):
    __tablename__ = "commands"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False,
    )
    agent_id: Mapped[str] = mapped_column(
        String, ForeignKey("agents.ap_id"), nullable=False
    )
    command: Mapped[str] = mapped_column(String, nullable=False)
    timestamp: Mapped[datetime | None] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=True
    )
    status: Mapped[str] = mapped_column(String, nullable=False, default="pending")
    agent: Mapped["Agents"] = relationship(back_populates="commands")

    def __repr__(self) -> str:
        return f"<Command(agent_id={self.agent_id}, command={self.command}, timestamp={self.timestamp})>"


# ---------------- Pydantic Models ----------------


class UserCreate(BaseModel):
    username: EmailStr
    password: str
    roles: list[str]


class UserRegister(BaseModel):
    """What the sign up form sends. The address is the username."""

    username: EmailStr
    password: str = Field(..., min_length=8)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    country: str = Field(..., min_length=1, max_length=100)
    phone: str | None = Field(None, max_length=40)
    organisation: str | None = Field(None, max_length=200)


class UserProfileUpdate(BaseModel):
    """What a user may change about their own account. The address and the
    roles are not among them; the first is the login and the second is for
    administrators."""

    first_name: str | None = Field(None, min_length=1, max_length=100)
    last_name: str | None = Field(None, min_length=1, max_length=100)
    country: str | None = Field(None, min_length=1, max_length=100)
    phone: str | None = Field(None, max_length=40)
    organisation: str | None = Field(None, max_length=200)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)


class UserPublic(BaseModel):
    """An account as the API describes it to its owner or an administrator."""

    model_config = ConfigDict(from_attributes=True)

    username: str
    roles: str
    first_name: str | None = None
    last_name: str | None = None
    phone: str | None = None
    organisation: str | None = None
    country: str | None = None
    created_at: datetime | None = None
    is_active: bool = True


class PasswordRecoveryRequest(BaseModel):
    username: EmailStr


class PasswordReset(BaseModel):
    token: str
    new_password: str


class UserUpdate(BaseModel):
    """What an administrator may change on any account."""

    password: str | None = Field(None, min_length=8)
    roles: list[str] | None = None
    # False disables the account without deleting it; True re enables it.
    is_active: bool | None = None
    # True restarts the account's age, so an expired account may log in again.
    renew: bool = False


class AgentCreate(BaseModel):
    ap_id: str
    password: str
    configuration: dict


class AgentConfiguration(BaseModel):
    ap_id: str
    configuration: dict
    supported_commands: list[str] | None = None


class AgentUpdate(BaseModel):
    password: str | None = None
    configuration: dict | None = None


class Agent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ap_id: str
    configuration: dict


class ThirdPartyAppCreate(BaseModel):
    app_name: str
    api_key: str
    permissions: dict


class ThirdPartyAppUpdate(BaseModel):
    api_key: str | None = None
    permissions: dict | None = None


class ThirdPartyApp(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    app_name: str
    api_key: str
    permissions: dict


class Token(BaseModel):
    access_token: str
    token_type: str
    expires_in: int


class TokenData(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    roles: str
    scopes: list[str] = []


class AgentTokenData(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ap_id: str
    onboard: bool
    scopes: list[str] = []


class CommandCreate(BaseModel):
    agent_id: uuid.UUID
    command: str


class CommandResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent_id: uuid.UUID
    command: str
    timestamp: datetime
    status: str


class EmulatorConfig(BaseModel):
    access_point_type: str
    num_access_points: int
    locations: list[str]
    num_devices: int
    duration: int


class MultiEmulatorRequest(BaseModel):
    emulators: list[EmulatorConfig]


# Emulator API request models
class EmulatorSpec(BaseModel):
    access_point_type: str = Field(..., pattern=r"^(5G|WiFi|LiFi)$")
    num_access_points: int = Field(..., gt=0, le=1000)
    # Accepts place names such as "Leeds" or "lat,lon" strings, which are
    # normalised to coordinates.
    locations: list[str]
    num_devices: int = Field(..., gt=0)
    duration: int = Field(..., gt=0)  # minutes


class EmulatorSpinupRequest(BaseModel):
    emulators: list[EmulatorSpec]

    @field_validator("emulators")
    @classmethod
    def not_empty(cls, v: list[EmulatorSpec]) -> list[EmulatorSpec]:
        if not v:
            raise ValueError("emulators must not be empty")
        return v


class AgentSummary(BaseModel):
    id: str
    name: str | None = None


class AgentPoint(BaseModel):
    ts: str  # timestamp in ISO 8601 format
    value: float


class AgentSeries(BaseModel):
    agent_id: str
    points: list[AgentPoint] = []
