"""Audit log, notifications and WebSocket fan-out (single-process; see docs/known_limitations.md)."""

import asyncio

from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import AuditLog, Notification, User


class Hub:
    def __init__(self):
        self.clients: set[WebSocket] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    def publish(self, message: dict) -> None:
        """Thread-safe. Messages carry ids only; clients refetch through authorised endpoints."""
        if self.loop and not self.loop.is_closed():
            asyncio.run_coroutine_threadsafe(self._send(message), self.loop)

    async def _send(self, message: dict) -> None:
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except Exception:
                self.clients.discard(ws)


hub = Hub()


def audit(db: Session, actor: str, action: str, investigation_id: int | None = None, **detail) -> None:
    db.add(AuditLog(actor=actor, action=action, investigation_id=investigation_id, detail=detail))


def notify(db: Session, user_ids, message: str, investigation_id: int | None) -> None:
    for uid in {u for u in user_ids if u}:
        db.add(Notification(user_id=uid, message=message, investigation_id=investigation_id))


def users_with_role(db: Session, *roles: str) -> list[int]:
    return list(db.scalars(select(User.id).where(User.role.in_(roles), User.is_active)))
