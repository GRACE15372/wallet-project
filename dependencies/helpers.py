from datetime import datetime, timedelta, timezone
from passlib.context import CryptContext
from datetime import datetime, timedelta
from jose import JWTError, jwt
from dotenv import load_dotenv
from dependencies.exceptions import JWTException
import os

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")

OVERDRAFT_LIMIT = float(os.getenv("OVERDRAFT_LIMIT", 100.0))
INTEREST_RATE = float(os.getenv("INTEREST_RATE", 1.5))

# Extension E2 - plafonds et alertes
DAILY_WITHDRAWAL_LIMIT = float(os.getenv("DAILY_WITHDRAWAL_LIMIT", 200000.0))
MIN_BALANCE = float(os.getenv("MIN_BALANCE", 5000.0))

EXCHANGE_RATE_URL = os.getenv("EXCHANGE_RATE_URL", "https://open.er-api.com/v6/latest")

if not SECRET_KEY or not ALGORITHM :
    raise RuntimeError("SECRET_KEY and ALGORITHM must be defined in .env")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(password: str, hashed_password: str) -> bool:
    return pwd_context.verify(password, hashed_password)

def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=60)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        raise JWTException("Invalid token")