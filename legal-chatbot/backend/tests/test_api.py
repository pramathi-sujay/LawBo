"""These tests use a real PostgreSQL database:

    TEST_DATABASE_URL=postgresql://localhost/legal_chatbot_test pytest
"""

import json
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.assistant.graph import Assistant
from app.database import Database
from app.main import create_app
from tests.test_assistant import FakeGemini

URL = os.environ.get("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
def client(retriever):
    with TestClient(create_app(Assistant(retriever, FakeGemini()), Database(URL))) as client:
        yield client


def user():
    return {"X-User-Id": str(uuid4())}


def send(client, chat, message, headers):
    return client.post(f"/api/chats/{chat}", json={"message": message}, headers=headers)


def test_chat_is_streamed_and_saved(client):
    me, chat = user(), str(uuid4())
    response = send(client, chat, "someone stole my phone", me)
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line]
    assert [events[0]["type"], events[-1]["type"]] == ["sources", "done"]
    send(client, chat, "what is the punishment?", me)

    assert client.get("/api/chats", headers=me).json() == [
        {"id": chat, "title": "someone stole my phone"}
    ]
    saved = client.get(f"/api/chats/{chat}", headers=me).json()
    assert [m["role"] for m in saved] == ["user", "assistant"] * 2
    assert saved[1]["sources"] and saved[1]["status"] == "ok"


def test_other_people_cannot_touch_my_chat(client):
    me, stranger, chat = user(), user(), str(uuid4())
    send(client, chat, "someone stole my phone", me)
    assert client.get(f"/api/chats/{chat}", headers=stranger).json() == []
    assert client.get("/api/chats", headers=stranger).json() == []
    assert send(client, chat, "hello there", stranger).status_code == 404
    client.delete(f"/api/chats/{chat}", headers=stranger)
    assert client.get(f"/api/chats/{chat}", headers=me).json() != []


def test_delete_chat(client):
    me, chat = user(), str(uuid4())
    send(client, chat, "someone stole my phone", me)
    assert client.delete(f"/api/chats/{chat}", headers=me).status_code == 204
    assert client.get("/api/chats", headers=me).json() == []


def test_bad_requests_are_refused(client):
    assert send(client, uuid4(), "", user()).status_code == 422
    assert client.get("/api/chats").status_code == 422
