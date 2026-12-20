import os
import psycopg
import pytest
from fastapi.testclient import TestClient
from deskpilot.api import create_app
from deskpilot.mcp_client import lookup_leave

pytestmark = [pytest.mark.integration,pytest.mark.skipif(
    not all(os.getenv(s) for s in ("TEST_ADMIN_DATABASE_URL","TEST_MCP_DATABASE_URL","TEST_TICKET_DATABASE_URL")),
    reason="Requires real seeded PostgreSQL credentials (CI or Docker)"
)]

@pytest.mark.asyncio
async def test_real_mcp_to_postgres(agent,settings):
    response=await agent.ask("How many leave days does E102 have left?","E102")
    assert response.status=="answered",response.model_dump()
    assert "12 annual leave days" in response.answer
    assert "6 sick leave days" in response.answer
    assert "2026-12-20" in response.answer
    second=await lookup_leave(settings.mcp_database_url,"E103","E103")
    assert second["annual_remaining"]==17
    assert (await lookup_leave(settings.mcp_database_url,"E103","E102"))["status"]=="forbidden"

def test_database_roles_cannot_write_or_read_unrelated_tables(settings):
    with psycopg.connect(settings.mcp_database_url) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("UPDATE employee_leave SET annual_used=0 WHERE employee_id='E102'")
        conn.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("SELECT * FROM tickets")
    with psycopg.connect(settings.ticket_database_url) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("SELECT * FROM employee_leave")

def test_ticket_confirmation_persists_and_redacts(settings):
    with TestClient(create_app(settings)) as client:
        client.post("/api/login",json={"employee_id":"E102","pin":"demo102"})
        result=client.post("/api/chat",json={"question":"Create a ticket for my laptop."}).json()
        assert result["status"]=="escalation"
        ticket=client.post("/api/tickets",json={"category":"IT","summary":"Laptop issue; contact fake@example.invalid"}).json()
        assert ticket["status"]=="OPEN"
    with psycopg.connect(os.environ["TEST_ADMIN_DATABASE_URL"]) as conn:
        employee,content=conn.execute("SELECT employee_id, summary FROM tickets WHERE ticket_id=%s",(ticket["ticket_id"],)).fetchone()
        assert employee=="E102"
        assert "[REDACTED EMAIL]" in content and "fake@example.invalid" not in content
