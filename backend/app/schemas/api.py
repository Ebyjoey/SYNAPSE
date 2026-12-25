from typing import Literal

from pydantic import BaseModel, EmailStr, Field

Role = Literal["ADMIN", "ANALYST", "REVIEWER"]
Priority = Literal["LOW", "MEDIUM", "HIGH"]


class Register(BaseModel):
    email: EmailStr
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=72)


class Login(BaseModel):
    email: EmailStr
    password: str = Field(max_length=72)


class UserPatch(BaseModel):
    role: Role | None = None
    is_active: bool | None = None


class Simulate(BaseModel):
    customer_id: str
    amount: float = Field(gt=0, le=1_000_000)
    city: str
    category: str
    new_device: bool = False


class CreateInvestigation(BaseModel):
    transaction_id: str


class StatusPatch(BaseModel):
    status: Literal["INVESTIGATING", "PENDING_REVIEW", "ESCALATED", "CLOSED"]
    note: str = Field(default="", max_length=2000)


class PriorityPatch(BaseModel):
    priority: Priority


class Assign(BaseModel):
    assignee_id: int


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    kind: Literal["NOTE", "EVIDENCE"] = "NOTE"


class Review(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    comment: str = Field(min_length=3, max_length=4000)


class AIInvestigate(BaseModel):
    investigation_id: int


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class Chat(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    transaction_id: str | None = None
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)


class Train(BaseModel):
    timesteps: int = Field(default=50_000, ge=2048, le=500_000)


class PolicyIn(BaseModel):
    content: str = Field(min_length=20, max_length=20_000)
