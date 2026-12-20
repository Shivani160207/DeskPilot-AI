import uuid
import psycopg
from .security import canonicalize, injection_detected, redact

def create_ticket(database_url: str, employee_id: str, category: str, summary: str) -> str:
    """Mock enterprise ticket tool backed by a real PostgreSQL record."""
    if category not in {"HR", "IT"} or injection_detected(summary):
        raise ValueError("Invalid ticket request")
    summary = redact(canonicalize(summary))
    if not 3 <= len(summary) <= 500:
        raise ValueError("Invalid ticket summary")
    ticket_id = str(uuid.uuid4())
    with psycopg.connect(database_url, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tickets (ticket_id, employee_id, category, summary) VALUES (%s, %s, %s, %s)",
                (ticket_id, employee_id, category, summary),
            )
    return ticket_id
