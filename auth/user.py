import sqlite3
from dependencies.exceptions import DuplicateEmailError
from datetime import datetime, timezone
from models.custom import CustomUser, CustomUserCreate, CustomUserUpdate
from dependencies.helpers import (
    verify_password, 
    hash_password,
    create_access_token,
    decode_access_token
)
from dependencies.database import get_db_connection
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from dependencies.exceptions import DuplicateEmailError, JWTException

auth2_scheme = OAuth2PasswordBearer(tokenUrl="/custom/login")
auth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/custom/login", auto_error=False)

def get_current_user(token: str = Depends(auth2_scheme)) -> CustomUser:
    try:
        payload = decode_access_token(token)
    except JWTException:
        raise HTTPException(
            status_code = 401,
            detail = "Invalid or expired token",
            headers = {"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("user_id")
    if user_id is None:
        raise HTTPException(
            status_code = 401,
            detail = "Invalid token",
            headers = {"WWW-Authenticate": "Bearer"},
        )

    user = get_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code = 401,
            detail = "User not found",
            headers = {"WWW-Authenticate": "Bearer"},
        )

    return user


def get_current_user_optional(token: str | None = Depends(auth2_scheme_optional)) -> CustomUser | None:
    """Comme get_current_user, mais renvoie None au lieu de 401 (page HTML)."""
    if token is None:
        return None
    try:
        payload = decode_access_token(token)
    except JWTException:
        return None

    user_id = payload.get("user_id")
    if user_id is None:
        return None
    return get_user_by_id(user_id)


def create_user(user: CustomUserCreate) -> CustomUser:
    hashed_password = hash_password(user.password)
    created_at = datetime.now(timezone.utc).isoformat()

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (username, email, hashed_password, created_at) VALUES (?, ?, ?, ?)",
            (user.username, user.email, hashed_password, created_at),
        )
        conn.commit()
        user_id = cursor.lastrowid
    except sqlite3.IntegrityError as exc:
        raise DuplicateEmailError(user.email) from exc
    finally:
        conn.close()

    return CustomUser(
        user_id=user_id,
        username=user.username,
        email=user.email,
        created_at=created_at,
    )

def login_user(email: str, password: str) -> CustomUser | None:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
    user_row = cursor.fetchone()
    conn.close()

    if user_row and verify_password(password, user_row["hashed_password"]):
        token_data = {"user_id": user_row["user_id"], "email": user_row["email"]}
        access_token = create_access_token(token_data)

        return {"access_token": access_token, "token_type": "bearer"}
    
    return None


def update_user(user_id: int, user_update: CustomUserUpdate) -> CustomUser | None:
    conn = get_db_connection()
    cursor = conn.cursor()

    # Fetch the existing user
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    existing_user = cursor.fetchone()

    if not existing_user:
        conn.close()
        return None

    # Prepare the updated values
    updated_username = user_update.username or existing_user["username"]
    updated_email = user_update.email or existing_user["email"]
    updated_password = hash_password(user_update.password) if user_update.password else existing_user["hashed_password"]
    updated_at = datetime.now(timezone.utc).isoformat()

    # Update the user in the database
    cursor.execute(
        "UPDATE users SET username = ?, email = ?, hashed_password = ?, updated_at = ? WHERE user_id = ?",
        (updated_username, updated_email, updated_password, updated_at, user_id),
    )
    conn.commit()
    conn.close()

    return CustomUser(
        user_id=user_id,
        username=updated_username,
        email=updated_email,
        created_at=existing_user["created_at"],
        updated_at=updated_at,
    )

def get_user_by_id(user_id: int) -> CustomUser | None:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user_row = cursor.fetchone()
    conn.close()

    if user_row:
        return CustomUser(
            user_id=user_row["user_id"],
            username=user_row["username"],
            email=user_row["email"],
            created_at=user_row["created_at"],
            updated_at=user_row["updated_at"],
        )
    
    return None


def get_user_by_email(email: str) -> CustomUser | None:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
    user_row = cursor.fetchone()
    conn.close()

    if user_row:
        return CustomUser(
            user_id=user_row["user_id"],
            username=user_row["username"],
            email=user_row["email"],
            created_at=user_row["created_at"],
            updated_at=user_row["updated_at"],
        )
    
    return None