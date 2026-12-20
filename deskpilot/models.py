from typing import Literal
from pydantic import BaseModel, Field

class Source(BaseModel):
    id: str
    title: str
    path: str
    version: str
    excerpt: str

class Answer(BaseModel):
    answer: str
    status: Literal["answered", "blocked", "unknown", "escalation", "error"]
    route: str
    sources: list[Source] = Field(default_factory=list)
    activity: list[str] = Field(default_factory=list)
    mode: str
    latency_ms: int = 0
    ticket_id: str | None = None

class Login(BaseModel):
    employee_id: str = Field(pattern=r"^E\d{3}$")
    pin: str = Field(min_length=1, max_length=100)

class Question(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    channel: Literal["text", "voice"] = "text"

class TicketRequest(BaseModel):
    category: Literal["HR", "IT"]
    summary: str = Field(min_length=3, max_length=500)
