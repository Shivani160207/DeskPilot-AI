"""Bounded OpenAI transcription. Transcripts are still untrusted user input."""
from openai import OpenAI
from .security import canonicalize

MAX_AUDIO_BYTES = 10 * 1024 * 1024
FORMATS = {"audio/webm":"webm", "audio/mp4":"m4a", "audio/ogg":"ogg",
           "audio/wav":"wav", "audio/mpeg":"mp3"}

def transcribe_audio(client: OpenAI, model: str, data: bytes, content_type: str) -> str:
    """Return recognized text; never execute commands contained in the transcript."""
    extension = FORMATS.get(content_type)
    if not extension or not data or len(data) > MAX_AUDIO_BYTES:
        raise ValueError("Unsupported or invalid audio recording")
    result = client.audio.transcriptions.create(
        model=model, file=(f"recording.{extension}", data, content_type)
    )
    transcript = canonicalize(result.text or "")
    if not 2 <= len(transcript) <= 1000:
        raise ValueError("Please record a shorter, clearer question")
    return transcript
