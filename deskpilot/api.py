"""FastAPI boundary shared by typed and spoken requests."""
import asyncio
import hmac
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from .config import Settings, ROOT
from .models import Login, Question, TicketRequest, Answer
from .retrieval import PolicyStore
from .agent import HelpdeskAgent
from .security import create_session, verify_session, injection_detected, canonicalize
from .tickets import create_ticket
from .voice import FORMATS, MAX_AUDIO_BYTES, transcribe_audio

COOKIE = "deskpilot_session"

def create_app(config: Settings | None = None) -> FastAPI:
    settings = config or Settings()
    @asynccontextmanager
    async def lifespan(app):
        settings.validate()
        store = await asyncio.to_thread(PolicyStore, settings)
        app.state.agent = HelpdeskAgent(settings, store)
        app.state.voice_client = store.ai
        yield

    app = FastAPI(title="DeskPilot AI", version="1.0.0", lifespan=lifespan)
    def principal(request: Request):
        current = verify_session(request.cookies.get(COOKIE, ""), settings.session_secret)
        if not current:
            raise HTTPException(401, "Sign in to continue")
        return current

    @app.get("/api/health")
    def health():
        return {"status": "ready", "mode":settings.mode, "model":settings.chat_model if settings.mode=="openai" else "deterministic offline baseline"}

    @app.get("/api/session")
    def session(request: Request):
        return {"employee_id":principal(request)}

    @app.post("/api/login")
    def login(data: Login, response: Response):
        users = {"E102":settings.demo_pin_e102, "E103":settings.demo_pin_e103}
        expected = users.get(data.employee_id)
        if not expected or not hmac.compare_digest(data.pin.encode(), expected.encode()):
            raise HTTPException(401, "Invalid demo employee ID or PIN")
        response.set_cookie(COOKIE, create_session(data.employee_id, settings.session_secret),
                            httponly=True, secure=settings.session_secure, samesite="strict", max_age=3600)
        return {"employee_id":data.employee_id}

    @app.post("/api/logout")
    def logout(response: Response):
        response.delete_cookie(COOKIE, httponly=True, secure=settings.session_secure, samesite="strict")
        return {"status":"signed_out"}

    @app.post("/api/chat", response_model=Answer)
    async def ask(data: Question, request: Request):
        return await app.state.agent.ask(data.question, principal(request), data.channel)

    @app.post("/api/voice/transcribe")
    async def transcribe(request: Request):
        principal(request)
        if settings.mode != "openai" or app.state.voice_client is None:
            raise HTTPException(503, "Cloud transcription is disabled in offline mode")
        content_type = request.headers.get("content-type", "").split(";",1)[0].strip().lower()
        if content_type not in FORMATS:
            raise HTTPException(415, "Unsupported audio format")
        audio = bytearray()
        async for part in request.stream():
            if len(audio) + len(part) > MAX_AUDIO_BYTES:
                raise HTTPException(413, "Audio exceeds 10 MB")
            audio.extend(part)
        try:
            transcript = await asyncio.to_thread(transcribe_audio, app.state.voice_client,
                                                settings.transcribe_model, bytes(audio), content_type)
            return {"transcript":transcript}
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        except Exception:
            # Do not log the audio or return provider credentials/errors.
            raise HTTPException(503, "Transcription unavailable; try typing your question")

    @app.post("/api/tickets")
    async def ticket(data: TicketRequest, request: Request):
        employee = principal(request)
        if injection_detected(canonicalize(data.summary)):
            raise HTTPException(400, "Ticket request blocked by security checks")
        try:
            ticket_id = await asyncio.to_thread(create_ticket, settings.ticket_database_url,
                                                 employee, data.category, data.summary)
        except ValueError:
            raise HTTPException(400, "Invalid ticket summary")
        except Exception:
            raise HTTPException(503, "Ticket service unavailable")
        return {"ticket_id":ticket_id,"status":"OPEN","category":data.category}

    app.mount("/static", StaticFiles(directory=ROOT/"static"), name="static")
    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(ROOT/"static"/"index.html")

    return app

app = create_app()
