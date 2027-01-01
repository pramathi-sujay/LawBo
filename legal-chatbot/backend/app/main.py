import json
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, Header, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.assistant.graph import Assistant
from app.assistant.llm import Gemini
from app.database import Database
from app.search.retriever import Retriever

# There is no login. The browser makes a random id once and sends it with every request.
Owner = Annotated[UUID, Header(alias="X-User-Id")]


class Question(BaseModel):
    message: str = Field(min_length=2, max_length=2000)


def create_app(assistant: Assistant | None = None, database: Database | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db = database or Database()
        app.state.db.open()
        app.state.assistant = assistant or Assistant(Retriever(), Gemini())
        yield
        app.state.db.close()

    app = FastAPI(title="Legal Chatbot API", lifespan=lifespan)

    @app.get("/api/health")
    def health() -> dict:
        bot = app.state.assistant
        return {"sections": len(bot.retriever.sections), "model_ready": bot.llm.available}

    @app.get("/api/chats")
    def list_chats(owner: Owner) -> list[dict]:
        return app.state.db.list_chats(owner)

    @app.get("/api/chats/{chat_id}")
    def read_chat(chat_id: UUID, owner: Owner) -> list[dict]:
        return app.state.db.get_messages(chat_id, owner)

    @app.delete("/api/chats/{chat_id}", status_code=204)
    def delete_chat(chat_id: UUID, owner: Owner) -> None:
        app.state.db.delete_chat(chat_id, owner)

    @app.post("/api/chats/{chat_id}")
    async def send_message(chat_id: UUID, question: Question, owner: Owner) -> StreamingResponse:
        db = app.state.db
        existing_owner = await run_in_threadpool(db.chat_owner, chat_id)
        if existing_owner not in (None, owner):
            raise HTTPException(404, "Chat not found")
        history = await run_in_threadpool(db.get_messages, chat_id, owner)

        async def events():
            details: dict = {}
            async for event in app.state.assistant.reply(question.message, history):
                if event["type"] == "sources":
                    details |= {"sources": event["sources"], "notes": event["notes"]}
                if event["type"] == "done":
                    details |= {"cited": event["cited"], "status": event["status"]}
                    await run_in_threadpool(
                        db.save_turn, chat_id, owner, question.message, event["text"], details
                    )
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        return StreamingResponse(events(), media_type="text/event-stream")

    return app


app = create_app()
