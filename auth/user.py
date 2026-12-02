from models.custom import CustomUser, CustomUserCreate, CustomUserUpdate
from dependencies.helpers import verify_password, hash_password
from dependencies.database import get_db_connection


def create_user(user: CustomUserCreate) -> CustomUser:
    hashed_password = hash_password(user.password)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (username, email, hashed_password, created_at) VALUES (?, ?, ?, ?)",
        (user.username, user.email, hashed_password, user.created_at),
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()
    return CustomUser(
        user_id=user_id,
        username=user.username,
        email=user.email,
        created_at=user.created_at,
        updated_at=None,
    )

def login_user(email: str, password: str) -> CustomUser | None:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
    user_row = cursor.fetchone()
    conn.close()

    if user_row and verify_password(password, user_row["hashed_password"]):
        return CustomUser(
            user_id=user_row["user_id"],
            username=user_row["username"],
            email=user_row["email"],
            created_at=user_row["created_at"],
            updated_at=user_row["updated_at"],
        )
    return None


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