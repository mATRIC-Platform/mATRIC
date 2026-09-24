from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt import PyJWTError
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from .config import settings
from .database import DatabaseManager, get_db_manager
from .models import (  # Assuming these are in models.py
    AgentTokenData,
    TokenData,
)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


class AuthManager:
    def verify_password(self, plain_password, hashed_password):
        return pwd_context.verify(plain_password, hashed_password)

    def hash_password(self, password):
        return pwd_context.hash(password)

    def create_access_token(self, data: dict, expires_delta: timedelta | None = None):
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(
                minutes=settings.access_token_expire_minutes
            )
        to_encode.update({"exp": expire})
        if "sub" not in to_encode:
            raise ValueError("Token data should include sub field")

        encoded_jwt = jwt.encode(
            to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
        )
        return encoded_jwt

    def authenticate_user(
        self, username: str, password: str, db_manager: DatabaseManager
    ):
        user = db_manager.get_user(username)
        if not user:
            return None
        if not self.verify_password(password, user.password_hash):
            return None
        return user

    def authenticate_onboard_agent(
        self, username: str, password: str, db_manager: DatabaseManager
    ):
        agent = db_manager.get_agent_by_username(username)
        if agent and self.verify_password(password, agent.password_hash):
            if agent.onboard:
                return agent
            else:
                agent.onboard = True
                db_manager.update_agent_onboard_status(agent)
                return agent
        return None

    def account_has_expired(self, user) -> bool:
        """True when the deployment sets an expiry and the account is older than it.

        Administrators never expire, so a deployment cannot lock itself out.
        """
        days = settings.account_expiry_days
        if not days or "admin" in (user.roles or "") or not user.created_at:
            return False
        created = user.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - created > timedelta(days=days)

    def authenticate_third_party_app(
        self, app_name: str, api_key: str, db_manager: DatabaseManager
    ):
        app = db_manager.get_third_party_app(app_name)
        if not app or app.api_key != api_key:
            return None
        return app

    def get_current_user(self, token: str, db_manager: DatabaseManager):
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            payload = jwt.decode(
                token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
            username: str = payload.get("sub")
            if username is None:
                raise credentials_exception
        except PyJWTError:
            raise credentials_exception
        user = db_manager.get_user(username)
        if user is None:
            raise credentials_exception
        return user

    def get_current_agent(
        self, token: str, db: DatabaseManager = Depends(get_db_manager)
    ) -> AgentTokenData:
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate agent credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            payload = jwt.decode(
                token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
            ap_id: str = payload.get("sub")
            if ap_id is None:
                raise credentials_exception
        except PyJWTError:
            raise credentials_exception
        agent = db.get_agent_by_username(ap_id)
        if agent is None:
            raise credentials_exception

        if not agent.onboard:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Agent is not onboard"
            )
        return AgentTokenData(ap_id=agent.ap_id, onboard=agent.onboard)

    def get_current_third_party_app(self, token: str, db_manager: DatabaseManager):
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate third-party app credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            payload = jwt.decode(
                token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
            app_name: str = payload.get("sub")
            if app_name is None:
                raise credentials_exception
        except PyJWTError:
            raise credentials_exception
        app = db_manager.get_third_party_app(app_name)
        if app is None:
            raise credentials_exception
        return app

    # New unified authentication function
    def get_authenticated_user_or_app(
        self, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db_manager)
    ) -> TokenData:
        """
        Unified authentication function that validates the token for both user and third-party app.
        """
        try:
            # Decode the JWT token
            payload = jwt.decode(
                token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
            scope: str = payload.get("scope")
            sub: str = payload.get("sub")

            # Check for valid structure
            if not sub or not scope:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token structure",
                )

            # Check if it's a user or third-party app based on scope
            if scope == "user":
                return get_current_user(token, db)  # Validate as a user
            elif scope == "third_party_app":
                return get_current_third_party_app(
                    token, db
                )  # Validate as a third-party app
            else:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token scope",
                )

        except PyJWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
            )


auth_manager = AuthManager()


# Dependency to get the current user
def get_current_user(
    token: str = Depends(oauth2_scheme), db: DatabaseManager = Depends(get_db_manager)
) -> TokenData:
    return auth_manager.get_current_user(token, db)


# Dependency to get the current agent
def get_current_agent(
    token: str = Depends(oauth2_scheme), db: DatabaseManager = Depends(get_db_manager)
) -> TokenData:
    return auth_manager.get_current_agent(token, db)


# Dependency to get the current third-party app
def get_current_third_party_app(
    token: str = Depends(oauth2_scheme), db: DatabaseManager = Depends(get_db_manager)
) -> TokenData:
    return auth_manager.get_current_third_party_app(token, db)


def get_authenticated_user_or_app(
    token: str = Depends(oauth2_scheme), db: DatabaseManager = Depends(get_db_manager)
) -> TokenData:
    return auth_manager.get_authenticated_user_or_app(token, db)
