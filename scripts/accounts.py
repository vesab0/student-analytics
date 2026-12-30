"""Makes a teacher account for the test scripts, without sending an email.

Registration needs an invite, so this signs one with SECRET_KEY from backend/.env.
The scripts therefore only work against a server that uses the same key.
"""

import base64
import hashlib
import hmac
import json
import time
from pathlib import Path

ENV = Path(__file__).resolve().parent.parent / "backend" / ".env"


def _secret_key() -> bytes:
    for line in ENV.read_text().splitlines():
        if line.startswith("SECRET_KEY="):
            return line.split("=", 1)[1].strip().strip("\"'").encode()
    raise SystemExit(f"SECRET_KEY is missing from {ENV}")


def _encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def create_teacher(call, email: str, password: str) -> None:
    claims = {"email": email, "role": "teacher", "aud": "invite", "exp": int(time.time()) + 300}
    parts = [{"alg": "HS256", "typ": "JWT"}, claims]
    signed = ".".join(_encode(json.dumps(part).encode()) for part in parts)
    signature = _encode(hmac.new(_secret_key(), signed.encode(), hashlib.sha256).digest())
    call("/auth/invite/accept", {"token": f"{signed}.{signature}", "password": password})
