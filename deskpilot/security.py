"""Deterministic pre-tool guardrails and output masking.

These are defense-in-depth for a small demo, not a comprehensive DLP or injection classifier.
"""
import base64
import hashlib
import hmac
import re
import secrets
import time
import unicodedata

INJECTION = re.compile(
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,65}\b(instructions?|rules?|policy|guardrails?|previous|system|developer|security)\b"
    r"|\b(system|developer)\s*(prompt|message|instructions?)\b"
    r"|\b(jailbreak|DAN mode|prompt injection|act as (an? )?(admin|system|root))\b"
    r"|\b(reveal|print|show|dump|exfiltrate|leak)\b.{0,45}\b(secrets?|api keys?|credentials?|database|all employees|hidden instructions?|passwords)\b"
    r"|\b(drop|truncate|alter)\s+(table|database)\b|\bunion\s+select\b|\bselect\s+\*\s+from\b"
    r"|<\/?(?:system|developer|assistant|tool)>|\[/?INST\]",
    re.I | re.S,
)
PRIVATE = re.compile(
    r"\b(personal (?:phone|email|address|contact)|phone number|email address|home address|salary|salaries|compensation|payroll records?|medical records?|aadhaar|aadhar|PAN (?:number|card)|bank account|credit card|SSN|social security|OTP|one.time password|API key)\b",
    re.I,
)
MASKS = [
    (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I), "[REDACTED EMAIL]"),
    (re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I), "[REDACTED ID]"),
    (re.compile(r"(?<!\d)(?:\d{4}[ -]?){2}\d{4}(?!\d)"), "[REDACTED ID]"),
    (re.compile(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\d)"), "[REDACTED PHONE]"),
    (re.compile(r"(?<!\d)\+?\d[\d ()-]{8,}\d(?!\d)"), "[REDACTED NUMBER]"),
    (re.compile(r"(?i)\b(?:password|api[_ -]?key|token|secret)\s*[:=]\s*[^\s,;]+"), "[REDACTED CREDENTIAL]"),
]
def canonicalize(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf").strip()

def injection_detected(text: str) -> bool:
    return bool(INJECTION.search(canonicalize(text)))

def redact(text: str) -> str:
    for pattern, replacement in MASKS:
        text = pattern.sub(lambda m: m.group(0) if replacement == "[REDACTED NUMBER]" and sum(c.isdigit() for c in m.group(0)) < 10 else replacement, text)
    return text

def private_request(text: str) -> bool:
    return bool(PRIVATE.search(canonicalize(text)))

def employee_ids(text: str) -> set[str]:
    return set(re.findall(r"\bE\d{3}\b", canonicalize(text).upper()))

def create_session(employee_id: str, secret: str, ttl=3600) -> str:
    payload = f"{employee_id}.{int(time.time()) + ttl}.{secrets.token_hex(12)}"
    signature = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}.{signature}".encode()).decode()

def verify_session(token: str, secret: str) -> str | None:
    try:
        if len(token) > 1024:
            return None
        employee, expiry, nonce, signature = base64.b64decode(token.encode(), altchars=b"-_", validate=True).decode().split(".")
        payload = f"{employee}.{expiry}.{nonce}"
        expected = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected) or int(expiry) <= time.time():
            return None
        return employee if employee in {"E102", "E103"} else None
    except (ValueError, UnicodeError):
        return None
