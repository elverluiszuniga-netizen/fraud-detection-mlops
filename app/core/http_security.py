"""Reusable HTTP boundary controls for stateless model-serving APIs."""

import os
import secrets
from dataclasses import dataclass

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

DEFAULT_MAX_REQUEST_BODY_BYTES = 64 * 1024


@dataclass(frozen=True)
class HttpSecuritySettings:
    """Runtime settings for endpoint authentication and body-size limits."""

    metrics_bearer_token: str | None
    max_request_body_bytes: int = DEFAULT_MAX_REQUEST_BODY_BYTES

    @classmethod
    def from_environment(cls) -> HttpSecuritySettings:
        """Load validated settings without exposing secret values."""
        configured_limit = os.environ.get("MAX_REQUEST_BODY_BYTES")
        if configured_limit is None:
            request_limit = DEFAULT_MAX_REQUEST_BODY_BYTES
        else:
            try:
                request_limit = int(configured_limit)
            except ValueError as error:
                raise ValueError("MAX_REQUEST_BODY_BYTES must be an integer") from error
        if request_limit <= 0:
            raise ValueError("MAX_REQUEST_BODY_BYTES must be positive")
        return cls(
            metrics_bearer_token=os.environ.get("METRICS_BEARER_TOKEN"),
            max_request_body_bytes=request_limit,
        )


def metrics_token_is_valid(
    authorization: str | None, expected_token: str | None
) -> bool:
    """Compare a Bearer credential in constant time without logging it."""
    if expected_token is None or authorization is None:
        return False
    scheme, _, presented_token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not presented_token:
        return False
    return secrets.compare_digest(presented_token, expected_token)


def metrics_authentication_response(
    authorization: str | None, settings: HttpSecuritySettings
) -> JSONResponse | None:
    """Return a safe rejection for metrics requests without a valid credential."""
    if settings.metrics_bearer_token is None:
        return JSONResponse(status_code=503, content={"detail": "Metrics unavailable"})
    if authorization is None:
        return JSONResponse(
            status_code=401,
            content={"detail": "Metrics authentication required"},
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not metrics_token_is_valid(authorization, settings.metrics_bearer_token):
        return JSONResponse(
            status_code=403, content={"detail": "Metrics access denied"}
        )
    return None


class RequestBodyLimitMiddleware:
    """Reject oversized ASGI request bodies before they reach application handlers."""

    def __init__(self, app: ASGIApp, max_request_body_bytes: int) -> None:
        """Store the downstream ASGI application and a positive byte ceiling."""
        self.app = app
        self.max_request_body_bytes = max_request_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Buffer only valid-size HTTP bodies, rejecting excessive streamed payloads."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if self._declared_body_is_too_large(scope):
            await self._send_payload_too_large(scope, send)
            return

        messages = await self._receive_limited_body(receive)
        if messages is None:
            await self._send_payload_too_large(scope, send)
            return

        async def replay_receive() -> Message:
            if messages:
                return messages.pop(0)
            return {"type": "http.disconnect"}

        await self.app(scope, replay_receive, send)

    def _declared_body_is_too_large(self, scope: Scope) -> bool:
        """Reject a trustworthy oversized declaration without reading its body."""
        declared_sizes = [
            value
            for name, value in scope.get("headers", [])
            if name.lower() == b"content-length"
        ]
        for raw_size in declared_sizes:
            try:
                if int(raw_size) > self.max_request_body_bytes:
                    return True
            except ValueError:
                continue
        return False

    async def _receive_limited_body(self, receive: Receive) -> list[Message] | None:
        """Read ASGI chunks up to the ceiling and stop at the first overflow."""
        messages: list[Message] = []
        received_bytes = 0
        while True:
            message = await receive()
            messages.append(message)
            if message["type"] == "http.disconnect":
                return messages
            if message["type"] != "http.request":
                continue
            received_bytes += len(message.get("body", b""))
            if received_bytes > self.max_request_body_bytes:
                return None
            if not message.get("more_body", False):
                return messages

    @staticmethod
    async def _send_payload_too_large(scope: Scope, send: Send) -> None:
        """Return a minimal 413 response without echoing untrusted input."""
        response = JSONResponse(
            status_code=413, content={"detail": "Request body too large"}
        )

        async def unused_receive() -> Message:
            return {"type": "http.disconnect"}

        await response(scope, unused_receive, send)
