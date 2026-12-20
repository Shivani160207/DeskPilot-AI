import os
import pytest
from deskpilot.config import Settings
from deskpilot.retrieval import PolicyStore
from deskpilot.agent import HelpdeskAgent

@pytest.fixture(scope="session")
def settings(tmp_path_factory):
    return Settings(
        mode="offline",
        api_key="",
        chroma_path=str(tmp_path_factory.mktemp("chroma")),
        mcp_database_url=os.getenv("TEST_MCP_DATABASE_URL", "postgresql://unused"),
        ticket_database_url=os.getenv("TEST_TICKET_DATABASE_URL", "postgresql://unused"),
        session_secret="session-test-key-longer-than-thirty-two",
    )

@pytest.fixture(scope="session")
def store(settings):
    return PolicyStore(settings)

@pytest.fixture(scope="session")
def agent(settings,store):
    return HelpdeskAgent(settings,store)
