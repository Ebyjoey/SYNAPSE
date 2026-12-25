import time
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from app.api.deps import DB, Me, ok, require, row
from app.database.models import User
from app.schemas.api import Login, Register, UserPatch
from app.services import events, security

router = APIRouter()
_failures: dict[str, list[float]] = defaultdict(list)


def public(user: User) -> dict:
    return row(user, "password_hash")


@router.post("/auth/register", status_code=201, tags=["auth"])
def register(body: Register, db: DB):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    # Self-registration is always the least privileged role; an admin can change it.
    user = User(email=email, name=body.name, password_hash=security.hash_password(body.password), role="ANALYST")
    db.add(user)
    events.audit(db, email, "USER_REGISTERED")
    db.commit()
    return ok(public(user))


@router.post("/auth/login", tags=["auth"])
def login(body: Login, db: DB, request: Request):
    key = f"{request.client.host if request.client else ''}:{body.email.lower()}"
    recent = [t for t in _failures[key] if time.time() - t < 300]
    if len(recent) >= 8:
        raise HTTPException(429, "Too many failed attempts. Try again in a few minutes.")
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not user.is_active or not security.verify_password(body.password, user.password_hash):
        _failures[key] = [*recent, time.time()]
        raise HTTPException(401, "Invalid email or password")
    _failures.pop(key, None)
    return ok({"access_token": security.create_token(user.id), "token_type": "bearer", "user": public(user)})


@router.get("/auth/me", tags=["auth"])
def me(user: Me):
    return ok(public(user))


@router.get("/users", tags=["users"])
def users(db: DB, user: Me):
    rows = db.scalars(select(User).order_by(User.id)).all()
    if user.role != "ADMIN":  # others only need names for display and assignment
        return ok([{"id": u.id, "name": u.name, "role": u.role, "is_active": u.is_active} for u in rows])
    return ok([public(u) for u in rows])


@router.get("/users/{user_id}", tags=["users"])
def one_user(user_id: int, db: DB, user: Me):
    if user.role != "ADMIN" and user.id != user_id:
        raise HTTPException(403, "Your role does not permit this action")
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "User not found")
    return ok(public(target))


@router.patch("/users/{user_id}", tags=["users"], dependencies=[require("ADMIN")])
def patch_user(user_id: int, body: UserPatch, db: DB, user: Me):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "User not found")
    if target.id == user.id:
        raise HTTPException(409, "You cannot change your own role or status")
    changes = body.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(target, k, v)
    events.audit(db, user.email, "USER_UPDATED", target=target.email, **changes)
    db.commit()
    return ok(public(target))
