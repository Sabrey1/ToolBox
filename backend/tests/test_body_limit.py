import asyncio
import json

from app.core.body_limit import MAX_OCR_BODY_BYTES, BodySizeLimitMiddleware

UPLOAD_PATH = "/api/tools/image-to-text"


def run_asgi(middleware, *, path=UPLOAD_PATH, method="POST", headers=None, chunks=()):
    sent = []
    receive_calls = 0

    async def receive():
        nonlocal receive_calls
        if receive_calls >= len(chunks):
            return {"type": "http.disconnect"}
        chunk = chunks[receive_calls]
        receive_calls += 1
        return {
            "type": "http.request",
            "body": chunk,
            "more_body": receive_calls < len(chunks),
        }

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": headers or [],
    }
    asyncio.run(middleware(scope, receive, send))
    return sent, receive_calls


def status_of(sent):
    start = next(message for message in sent if message["type"] == "http.response.start")
    return start["status"]


def body_of(sent):
    return b"".join(
        message.get("body", b"")
        for message in sent
        if message["type"] == "http.response.body"
    )


def make_dummy_app(called):
    async def app(scope, receive, send):
        called.append(True)
        while True:
            message = await receive()
            if message["type"] != "http.request" or not message.get("more_body"):
                break
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok", "more_body": False})

    return app


def test_declared_content_length_over_limit_is_rejected_before_app_runs():
    called = []
    middleware = BodySizeLimitMiddleware(
        make_dummy_app(called), paths={UPLOAD_PATH}, max_body_bytes=10
    )

    sent, receive_calls = run_asgi(
        middleware,
        headers=[(b"content-length", b"11")],
        chunks=[b"should not be read"],
    )

    assert status_of(sent) == 413
    assert json.loads(body_of(sent)) == {"detail": "Request body is too large"}
    assert called == []
    assert receive_calls == 0


def test_streamed_body_without_content_length_is_cut_off_at_limit():
    called = []
    middleware = BodySizeLimitMiddleware(
        make_dummy_app(called), paths={UPLOAD_PATH}, max_body_bytes=10
    )

    sent, _ = run_asgi(middleware, chunks=[b"12345", b"67890", b"x", b"more"])

    assert status_of(sent) == 413
    assert json.loads(body_of(sent)) == {"detail": "Request body is too large"}
    assert called == [True]


def test_streamed_body_at_the_limit_is_allowed():
    called = []
    middleware = BodySizeLimitMiddleware(
        make_dummy_app(called), paths={UPLOAD_PATH}, max_body_bytes=10
    )

    sent, receive_calls = run_asgi(middleware, chunks=[b"12345", b"67890"])

    assert status_of(sent) == 200
    assert body_of(sent) == b"ok"
    assert called == [True]
    assert receive_calls == 2


def test_other_paths_and_methods_are_not_limited():
    called = []
    middleware = BodySizeLimitMiddleware(
        make_dummy_app(called), paths={UPLOAD_PATH}, max_body_bytes=10
    )

    sent_get, _ = run_asgi(
        middleware,
        method="GET",
        headers=[(b"content-length", b"999999")],
        chunks=[b"x" * 50],
    )
    sent_other, _ = run_asgi(
        middleware,
        path="/api/other",
        headers=[(b"content-length", b"999999")],
        chunks=[b"x" * 50],
    )

    assert status_of(sent_get) == 200
    assert status_of(sent_other) == 200
    assert called == [True, True]


def test_default_ocr_body_limit_leaves_room_for_multipart_overhead():
    assert MAX_OCR_BODY_BYTES == 11 * 1024 * 1024
