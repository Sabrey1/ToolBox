import json
from collections.abc import Iterable

from starlette.datastructures import Headers

MAX_OCR_BODY_BYTES = 11 * 1024 * 1024
MAX_PDF_BODY_BYTES = 21 * 1024 * 1024
LIMITED_METHODS = frozenset({"POST", "PUT", "PATCH"})


class _BodyTooLarge(Exception):
    pass


class BodySizeLimitMiddleware:
    """Reject oversized request bodies before FastAPI parses forms or auth.

    Checks ``Content-Length`` first for an immediate rejection, then counts
    streamed bytes so chunked uploads without a length are also bounded.
    """

    def __init__(
        self,
        app,
        *,
        paths: Iterable[str],
        max_body_bytes: int = MAX_OCR_BODY_BYTES,
    ) -> None:
        if max_body_bytes <= 0:
            raise ValueError("max_body_bytes must be greater than zero")
        self.app = app
        self.paths = frozenset(paths)
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope, receive, send) -> None:
        if (
            scope.get("type") != "http"
            or scope.get("method") not in LIMITED_METHODS
            or scope.get("path") not in self.paths
        ):
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        declared_length = headers.get("content-length")
        if declared_length is not None:
            try:
                if int(declared_length) > self.max_body_bytes:
                    await self._send_too_large(send)
                    return
            except ValueError:
                pass

        received = 0
        response_started = False

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message.get("type") == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_body_bytes:
                    raise _BodyTooLarge()
            return message

        async def tracking_send(message):
            nonlocal response_started
            if message.get("type") == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _BodyTooLarge:
            if not response_started:
                await self._send_too_large(send)

    @staticmethod
    async def _send_too_large(send) -> None:
        body = json.dumps({"detail": "Request body is too large"}).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                    (b"cache-control", b"no-store"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body, "more_body": False})
