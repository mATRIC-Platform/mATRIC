from datetime import timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from jwt import PyJWTError
from sqlalchemy.orm import Session

from ..auth import auth_manager, get_current_user
from ..config import settings
from ..database import DatabaseManager
from ..dependencies import get_db
from ..models import (
    PasswordChange,
    PasswordRecoveryRequest,
    PasswordReset,
    TokenData,
    UserCreate,
    UserProfileUpdate,
    UserPublic,
    UserRegister,
    UserUpdate,
)
from ..utils.mailer import send_reset_password_email

router = APIRouter()


# bootstrap endpoint: creates the first admin with roles chosen by the caller, but
# only while no admin exists yet. As soon as any user holds the admin role
# this endpoint locks itself and returns 403, which automates the documented
# intent that it be disabled after initial setup.
@router.post("/public", response_model=TokenData, openapi_extra={"security": []})
async def create_first_user(user: UserCreate, db: Session = Depends(get_db)):
    db_manager = DatabaseManager(db)
    admin_exists = any("admin" in (u.roles or "") for u in db_manager.get_all_users())
    if admin_exists:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="initial setup already completed; use /signup to register",
        )
    existing_user = db_manager.get_user(user.username)
    if existing_user:
        raise HTTPException(status_code=400, detail="username already registered")
    password_hash = auth_manager.hash_password(user.password)
    new_user = db_manager.add_user(user.username, password_hash, user.roles)
    if not new_user:
        raise HTTPException(status_code=400, detail="user creation failed")
    return new_user


# public registration: everyone who registers through this endpoint is a
# standard user. Roles are never accepted from the client; admins assign
# roles through the authenticated user management endpoints.
@router.post("/signup", response_model=TokenData, openapi_extra={"security": []})
async def register_user(user: UserRegister, db: Session = Depends(get_db)):
    db_manager = DatabaseManager(db)
    existing_user = db_manager.get_user(user.username)
    if existing_user:
        raise HTTPException(status_code=400, detail="username already registered")
    password_hash = auth_manager.hash_password(user.password)
    new_user = db_manager.add_user(
        user.username,
        password_hash,
        ["user"],
        first_name=user.first_name,
        last_name=user.last_name,
        country=user.country,
        phone=user.phone,
        organisation=user.organisation,
    )
    if not new_user:
        raise HTTPException(status_code=400, detail="user creation failed")
    return new_user


# password recovery: issues a signed reset token and emails it to the user.
# The response is identical whether or not the address is registered, so the
# endpoint cannot be used to discover which addresses have accounts. The token
# carries a fingerprint of the current password hash, which makes every issued
# token invalid the moment the password changes.
@router.post("/password-recovery", response_model=dict, openapi_extra={"security": []})
async def recover_password(
    request: PasswordRecoveryRequest, db: Session = Depends(get_db)
):
    db_manager = DatabaseManager(db)
    user = db_manager.get_user(request.username)
    if user:
        token = auth_manager.create_access_token(
            data={
                "sub": user.username,
                "purpose": "password_reset",
                "fingerprint": user.password_hash[-12:],
            },
            expires_delta=timedelta(minutes=30),
        )
        send_reset_password_email(user.username, token)
    return {
        "detail": "If that address has an account, a password reset email has been sent"
    }


# password reset: verifies the signed token and sets the new password. The
# purpose claim stops login tokens being replayed here, and the fingerprint
# claim stops tokens issued before an earlier password change.
@router.post("/reset-password", response_model=dict, openapi_extra={"security": []})
async def reset_password(request: PasswordReset, db: Session = Depends(get_db)):
    invalid = HTTPException(status_code=400, detail="invalid or expired reset token")
    try:
        payload = jwt.decode(
            request.token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except PyJWTError:
        raise invalid
    if payload.get("purpose") != "password_reset":
        raise invalid
    username = payload.get("sub")
    if not username:
        raise invalid
    db_manager = DatabaseManager(db)
    user = db_manager.get_user(username)
    if not user or payload.get("fingerprint") != user.password_hash[-12:]:
        raise invalid
    if len(request.new_password) < 8:
        raise HTTPException(
            status_code=400, detail="password must be at least 8 characters"
        )
    password_hash = auth_manager.hash_password(request.new_password)
    updated = db_manager.update_user(username, password_hash)
    if not updated:
        raise HTTPException(status_code=400, detail="password update failed")
    return {"detail": "password has been reset"}


@router.post("/", response_model=TokenData)
async def create_user(
    user: UserCreate,
    db: Session = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
):
    if "admin" not in current_user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to create users",
        )

    db_manager = DatabaseManager(db)
    existing_user = db_manager.get_user(user.username)
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    password_hash = auth_manager.hash_password(user.password)
    new_user = db_manager.add_user(user.username, password_hash, user.roles)
    if not new_user:
        raise HTTPException(status_code=400, detail="User creation failed")
    return new_user


@router.put("/{username}", response_model=UserPublic)
async def update_user(
    username: str,
    user: UserUpdate,
    db: Session = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
):
    """An administrator changes an account: password, roles, disabled or
    enabled, or renewed so that an expired account may log in again. Nothing
    here deletes anything."""
    if "admin" not in current_user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update users",
        )

    db_manager = DatabaseManager(db)
    password_hash = auth_manager.hash_password(user.password) if user.password else None
    updated_user = db_manager.update_user(
        username, password_hash, user.roles, is_active=user.is_active, renew=user.renew
    )
    if not updated_user:
        raise HTTPException(status_code=404, detail="User not found")
    return updated_user


@router.delete("/{username}", response_model=dict)
async def delete_user(
    username: str,
    db: Session = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
):
    if "admin" not in current_user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete users",
        )

    db_manager = DatabaseManager(db)
    success = db_manager.delete_user(username)
    if not success:
        raise HTTPException(status_code=404, detail="User not found")
    return {"status": "success", "detail": f"User {username} deleted"}


@router.get("/me", response_model=UserPublic)
async def read_users_me(
    current_user: TokenData = Depends(get_current_user), db: Session = Depends(get_db)
):
    """The caller's own account, with the profile fields."""
    user = DatabaseManager(db).get_user(current_user.username)
    if not user:
        raise HTTPException(status_code=404, detail="user not found")
    return user


@router.patch("/me", response_model=UserPublic)
async def update_users_me(
    update: UserProfileUpdate,
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change the caller's own profile. The address and the roles cannot be
    changed here; the first is the login and the second is administrative."""
    user = DatabaseManager(db).update_user_profile(
        current_user.username, **update.model_dump(exclude_unset=True)
    )
    if not user:
        raise HTTPException(status_code=404, detail="user not found")
    return user


@router.patch("/me/password", response_model=dict)
async def change_password_me(
    change: PasswordChange,
    current_user: TokenData = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change the caller's own password, given the current one."""
    db_manager = DatabaseManager(db)
    user = db_manager.get_user(current_user.username)
    if not user or not auth_manager.verify_password(
        change.current_password, user.password_hash
    ):
        raise HTTPException(status_code=400, detail="The current password is incorrect")
    if change.current_password == change.new_password:
        raise HTTPException(
            status_code=400, detail="The new password must differ from the current one"
        )
    db_manager.update_user(
        current_user.username,
        password_hash=auth_manager.hash_password(change.new_password),
    )
    return {"message": "Password updated"}


@router.get("/{username}", response_model=UserPublic)
async def get_user(
    username: str,
    db: Session = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
):
    db_manager = DatabaseManager(db)
    user = db_manager.get_user(username)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/", response_model=list[UserPublic])
async def list_users(
    db: Session = Depends(get_db), current_user: TokenData = Depends(get_current_user)
):
    if "admin" not in current_user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to list users"
        )

    db_manager = DatabaseManager(db)
    users = db_manager.get_all_users()
    return users
