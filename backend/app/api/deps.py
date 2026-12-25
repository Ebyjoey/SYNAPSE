from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.database.models import Investigation, User
from app.services import security

bearer = HTTPBearer(auto_error=False)
DB = Annotated[Session, Depends(get_db)]


def current_user(db: DB, cred: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    try:
        user = db.get(User, security.decode_token(cred.credentials)) if cred else None
    except (jwt.PyJWTError, ValueError):
        user = None
    if not user or not user.is_active:
        raise HTTPException(401, "Not authenticated or session expired")
    return user


Me = Annotated[User, Depends(current_user)]


def require(*roles: str):
    def check(user: Me) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Your role does not permit this action")
        return user

    return Depends(check)


def get_case(db: Session, investigation_id: int, user: User) -> Investigation:
    inv = db.get(Investigation, investigation_id)
    # 404 rather than 403 so analysts cannot probe for other people's cases.
    if not inv or (user.role == "ANALYST" and inv.assignee_id != user.id):
        raise HTTPException(404, "Investigation not found")
    return inv


def ok(data, **meta) -> dict:
    """Every successful response uses the same envelope."""
    return {"data": data, "meta": meta}


def row(obj, *exclude: str) -> dict:
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name not in exclude}
