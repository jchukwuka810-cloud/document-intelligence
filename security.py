import base64
import binascii
import os
import secrets
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import PlainTextResponse


def add_login(app):
    user = os.getenv("APP_USER")
    password = os.getenv("APP_PASSWORD")
    if not user or not password:
        raise RuntimeError("Add APP_USER and APP_PASSWORD to your .env file")
    expected = f"{user}:{password}".encode()

    @app.middleware("http")
    async def require_login(request: Request, call_next):
        scheme, _, encoded = request.headers.get("authorization", "").partition(" ")
        try:
            given = base64.b64decode(encoded)
        except (binascii.Error, ValueError):
            given = b""

        if scheme.lower() != "basic" or not secrets.compare_digest(given, expected):
            return PlainTextResponse(
                "Login required", status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Documents"'},
            )

        # Stop other websites from using your saved login to change data
        origin = request.headers.get("origin")
        if request.method not in ("GET", "HEAD") and origin:
            if urlsplit(origin).netloc != request.headers.get("host"):
                return PlainTextResponse("Request blocked", status_code=403)

        return await call_next(request)
