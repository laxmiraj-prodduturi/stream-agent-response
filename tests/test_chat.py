"""Tests for the /chat/stream SSE endpoint."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport

from main import app


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_events(*payloads: dict):
    """Yields mock astream_events dicts matching LangGraph's v2 format."""
    for p in payloads:
        yield p


def _sse_lines(text: str) -> list[dict]:
    """Parses the raw SSE body into a list of event dicts."""
    events = []
    for line in text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[len("data: "):]))
    return events


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestHealth:
    def test_returns_ok(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestStreamChat:
    def _mock_stream(self, events):
        """Patches agent_graph.astream_events to return a fixed list of events."""
        async def fake_astream_events(state, version):
            for e in events:
                yield e

        return patch(
            "app.services.api.agent_graph.astream_events",
            side_effect=fake_astream_events,
        )

    def test_rejects_empty_query(self, client):
        resp = client.post("/chat/stream", json={"query": ""})
        assert resp.status_code == 422

    def test_rejects_missing_query(self, client):
        resp = client.post("/chat/stream", json={})
        assert resp.status_code == 422

    def test_streams_progress_and_token_events(self, client):
        fake_chunk = MagicMock()
        fake_chunk.content = "Hello"

        stream_events = [
            {"event": "on_chain_start", "name": "planner", "data": {}},
            {"event": "on_chain_end",   "name": "planner", "data": {}},
            {"event": "on_chat_model_stream", "name": "ChatOpenAI", "data": {"chunk": fake_chunk}},
        ]

        with self._mock_stream(stream_events):
            resp = client.post("/chat/stream", json={"query": "What is SSE?"})

        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]

        events = _sse_lines(resp.text)
        types = [e["type"] for e in events]

        assert "progress" in types
        assert "token" in types
        assert types[-1] == "done"

    def test_token_content_is_correct(self, client):
        fake_chunk = MagicMock()
        fake_chunk.content = "world"

        stream_events = [
            {"event": "on_chat_model_stream", "name": "ChatOpenAI", "data": {"chunk": fake_chunk}},
        ]

        with self._mock_stream(stream_events):
            resp = client.post("/chat/stream", json={"query": "test"})

        token_events = [e for e in _sse_lines(resp.text) if e["type"] == "token"]
        assert token_events[0]["content"] == "world"

    def test_empty_tokens_are_not_emitted(self, client):
        fake_chunk = MagicMock()
        fake_chunk.content = ""  # Empty token — should be suppressed

        stream_events = [
            {"event": "on_chat_model_stream", "name": "ChatOpenAI", "data": {"chunk": fake_chunk}},
        ]

        with self._mock_stream(stream_events):
            resp = client.post("/chat/stream", json={"query": "test"})

        token_events = [e for e in _sse_lines(resp.text) if e["type"] == "token"]
        assert len(token_events) == 0

    def test_error_event_emitted_on_exception(self, client):
        async def exploding_stream(state, version):
            raise RuntimeError("LLM call failed")
            yield  # makes it an async generator

        with patch("app.services.api.agent_graph.astream_events", side_effect=exploding_stream):
            resp = client.post("/chat/stream", json={"query": "test"})

        events = _sse_lines(resp.text)
        types = [e["type"] for e in events]
        assert "error" in types
        assert types[-1] == "done"

    def test_sse_headers_present(self, client):
        with self._mock_stream([]):
            resp = client.post("/chat/stream", json={"query": "test"})

        assert resp.headers.get("cache-control") == "no-cache"
        assert resp.headers.get("x-accel-buffering") == "no"
