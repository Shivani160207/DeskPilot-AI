from dataclasses import dataclass, field
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent.parent

@dataclass(frozen=True)
class Settings:
    mode: str = field(default_factory=lambda: os.getenv("AI_MODE", "offline"))
    api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    chat_model: str = field(default_factory=lambda: os.getenv("OPENAI_CHAT_MODEL", "gpt-6-luna"))
    embed_model: str = field(default_factory=lambda: os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small"))
    transcribe_model: str = field(default_factory=lambda: os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-transcribe"))
    chroma_path: str = field(default_factory=lambda: os.getenv("CHROMA_PATH", str(ROOT / ".chroma")))
    mcp_database_url: str = field(default_factory=lambda: os.getenv("MCP_DATABASE_URL", ""))
    ticket_database_url: str = field(default_factory=lambda: os.getenv("TICKET_DATABASE_URL", ""))
    session_secret: str = field(default_factory=lambda: os.getenv("SESSION_SECRET", ""))
    session_secure: bool = field(default_factory=lambda: os.getenv("SESSION_SECURE", "false").lower() == "true")
    demo_pin_e102: str = field(default_factory=lambda: os.getenv("DEMO_PIN_E102", "demo102"))
    demo_pin_e103: str = field(default_factory=lambda: os.getenv("DEMO_PIN_E103", "demo103"))
    policies_dir: Path = ROOT / "policies"

    def validate(self):
        if self.mode not in {"offline", "openai"}:
            raise ValueError("AI_MODE must be offline or openai.")
        if self.mode == "openai" and not self.api_key:
            raise ValueError("OPENAI_API_KEY is required in openai mode.")
        if not self.mcp_database_url or not self.ticket_database_url:
            raise ValueError("Both database URLs must be configured.")
        if len(self.session_secret) < 32:
            raise ValueError("SESSION_SECRET must be at least 32 characters.")
