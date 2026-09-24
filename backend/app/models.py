import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


# SQLAlchemy Models
class User(Base):
    __tablename__ = "users"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False,
    )
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    roles = Column(String, nullable=False)
    first_name = Column(String, nullable=True)
    last_name = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    organisation = Column(String, nullable=True)
    country = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=True, default=datetime.utcnow)
    # An administrator may disable an account without deleting it; nothing is
    # ever removed by expiry or by disabling, only the ability to log in.
    is_active = Column(Boolean, nullable=False, default=True)

    def __repr__(self):
        return f"<User(username={self.username}, roles={self.roles})>"


class Agents(Base):
    __tablename__ = "agents"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False,
    )
    ap_id = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    configuration = Column(JSON)
    onboard = Column(Boolean, default=False)
    emulator_started_at = Column(DateTime(timezone=True), nullable=True, index=True)
    commands = relationship("AgentCommand", back_populates="agent")

    def __repr__(self):
        return f"<Agent(ap_id={self.ap_id}, onboard={self.onboard})>"


class ThirdPartyApps(Base):
    __tablename__ = "third_party_apps"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False,
    )
    app_name = Column(String, unique=True, index=True, nullable=False)
    api_key = Column(String, nullable=False)
    permissions = Column(JSON, nullable=False)

    def __repr__(self):
        return f"<ThirdPartyApp(app_name={self.app_name})>"


# Command Model
class AgentCommand(Base):
    __tablename__ = "commands"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False,
    )
    agent_id = Column(
        String, ForeignKey("agents.ap_id"), nullable=False
    )  # Foreign key to Agents table
    command = Column(String, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    status = Column(String, nullable=False, default="pending")
    agent = relationship("Agents", back_populates="commands")

    def __repr__(self):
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

    username: str
    roles: str
    first_name: str | None = None
    last_name: str | None = None
    phone: str | None = None
    organisation: str | None = None
    country: str | None = None
    created_at: datetime | None = None
    is_active: bool = True

    model_config = {"from_attributes": True}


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
    id: uuid.UUID
    ap_id: str
    configuration: dict

    class Config:
        orm_mode = True


class ThirdPartyAppCreate(BaseModel):
    app_name: str
    api_key: str
    permissions: dict


class ThirdPartyAppUpdate(BaseModel):
    api_key: str | None = None
    permissions: dict | None = None


class ThirdPartyApp(BaseModel):
    id: uuid.UUID
    app_name: str
    api_key: str
    permissions: dict

    class Config:
        orm_mode = True


class Token(BaseModel):
    access_token: str
    token_type: str
    expires_in: int


class TokenData(BaseModel):
    username: str | None = None
    roles: str
    scopes: list[str] = []

    class Config:
        orm_mode = True


class AgentTokenData(BaseModel):
    ap_id: str
    onboard: bool
    scopes: list[str] = []

    class Config:
        orm_mode = True


class CommandCreate(BaseModel):
    agent_id: uuid.UUID
    command: str


class CommandResponse(BaseModel):
    id: uuid.UUID
    agent_id: uuid.UUID
    command: str
    timestamp: datetime
    status: str

    class Config:
        orm_mode = True


class EmulatorConfig(BaseModel):
    access_point_type: str
    num_access_points: int
    locations: list[str]
    num_devices: int
    duration: int


class MultiEmulatorRequest(BaseModel):
    emulators: list[EmulatorConfig]


# Emulator API request models (Pydantic v2)
class EmulatorSpec(BaseModel):
    access_point_type: str = Field(..., pattern=r"^(5G|WiFi|LiFi)$")
    num_access_points: int = Field(..., gt=0, le=1000)
    # Accepts place names (e.g. "Leeds") OR "lat,lon" strings. We’ll normalise to coordinates.
    locations: list[str]
    num_devices: int = Field(..., gt=0)
    duration: int = Field(..., gt=0)  # minutes


class EmulatorSpinupRequest(BaseModel):
    emulators: list[EmulatorSpec]

    @field_validator("emulators")
    @classmethod
    def not_empty(cls, v):
        if not v:
            raise ValueError("emulators must not be empty")
        return v


# Keep the legacy orm_mode setup from Pydantic v1 (harmless warning in v2)
for model in [
    UserCreate,
    UserUpdate,
    AgentCreate,
    AgentUpdate,
    ThirdPartyAppCreate,
    ThirdPartyAppUpdate,
]:
    model.Config = type("Config", (), {"orm_mode": True})


class AgentSummary(BaseModel):
    id: str
    name: str | None = None


class AgentPoint(BaseModel):
    ts: str  # timestamp in ISO 8601 format
    value: float


class AgentSeries(BaseModel):
    agent_id: str
    points: list[AgentPoint] = []
