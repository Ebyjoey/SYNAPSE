from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.config import get_settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode()[:72], hashed.encode())


def create_token(user_id: int) -> str:
    exp = datetime.now(UTC) + timedelta(minutes=get_settings().jwt_expire_minutes)
    return jwt.encode({"sub": str(user_id), "exp": exp}, get_settings().jwt_secret, algorithm="HS256")


def decode_token(token: str) -> int:
    return int(jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})["sub"])
