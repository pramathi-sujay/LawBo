"""The chatbot's steps, as a LangGraph workflow:

    understand ──> ask_back                     (one more fact is needed)
        └───────> find_law ──> explain          (the law was found)
                      └──────> not_found        (nothing matches, so don't guess)

Each step sends events to the chat screen while it works: sources, token and done.
"""

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator
from typing import TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from openai import OpenAIError

from app.assistant.llm import Gemini
from app.assistant.prompts import EXPLAIN, UNDERSTAND, question_with_sources
from app.models import Retrieval
from app.search.retriever import Retriever

log = logging.getLogger(__name__)

MAX_QUESTIONS_IN_A_ROW = 3
HISTORY_LENGTH = 10

NOT_FOUND = (
    "I couldn't find anything in the Acts I have that answers this, so I won't guess. "
    "Try rephrasing it, or name the Act or section you mean."
)
NO_MODEL = (
    "Here is the law that best matches your question. "
    "Add a Gemini API key to get it explained in plain language."
)
MODEL_FAILED = (
    "The language model isn't responding right now, so I can't explain this in plain language. "
    "The matching sections are still listed as sources."
)


class State(TypedDict, total=False):
    question: str
    history: list[dict]
    ask: str  # the follow-up question, when one is needed
    query: str  # what to search for
    found: Retrieval


class Assistant:
    def __init__(self, retriever: Retriever, llm: Gemini) -> None:
        self.retriever = retriever
        self.llm = llm

        graph = StateGraph(State)
        graph.add_node("understand", self.understand)
        graph.add_node("ask_back", self.ask_back)
        graph.add_node("find_law", self.find_law)
        graph.add_node("explain", self.explain)
        graph.add_node("not_found", self.not_found)

        graph.add_edge(START, "understand")
        graph.add_conditional_edges(
            "understand", lambda state: "ask_back" if state.get("ask") else "find_law",
            ["ask_back", "find_law"],
        )
        graph.add_conditional_edges(
            "find_law", lambda state: "explain" if state["found"].confident else "not_found",
            ["explain", "not_found"],
        )
        for last in ("ask_back", "explain", "not_found"):
            graph.add_edge(last, END)
        self.graph = graph.compile()

    async def reply(self, question: str, history: list[dict]) -> AsyncIterator[dict]:
        state = {"question": question, "history": history[-HISTORY_LENGTH:]}
        async for event in self.graph.astream(state, stream_mode="custom"):
            yield event

    async def understand(self, state: State) -> State:
        question, history = state["question"], state["history"]
        if not self.llm.available:
            return {"query": question}

        prompt = UNDERSTAND
        if questions_in_a_row(history) >= MAX_QUESTIONS_IN_A_ROW:
            prompt += '\n\nYou have asked enough questions. Choose "search" now.'
        messages = [{"role": "system", "content": prompt}, *plain(history),
                    {"role": "user", "content": question}]
        try:
            decision = read_json(await self.llm.complete(messages))
        except OpenAIError:
            log.exception("The model could not plan the next step; searching directly")
            decision = {}

        enough = questions_in_a_row(history) >= MAX_QUESTIONS_IN_A_ROW
        if decision.get("action") == "ask" and decision.get("question") and not enough:
            return {"ask": str(decision["question"])}
        # Keep the person's own words if the model gave no query.
        return {"query": str(decision.get("query") or question)}

    async def ask_back(self, state: State) -> State:
        send = get_stream_writer()
        send({"type": "token", "text": state["ask"]})
        send({"type": "done", "text": state["ask"], "cited": [], "status": "asking"})
        return {}

    async def find_law(self, state: State) -> State:
        return {"found": await asyncio.to_thread(self.retriever.search, state["query"])}

    async def not_found(self, state: State) -> State:
        text = "\n\n".join([*state["found"].notes, NOT_FOUND])
        send = get_stream_writer()
        send({"type": "token", "text": text})
        send({"type": "done", "text": text, "cited": [], "status": "not_found"})
        return {}

    async def explain(self, state: State) -> State:
        send, found = get_stream_writer(), state["found"]
        send({"type": "sources", "sources": [s.as_dict() for s in found.sources],
              "notes": found.notes})
        if not self.llm.available:
            send({"type": "token", "text": NO_MODEL})
            send({"type": "done", "text": NO_MODEL, "cited": [], "status": "no_model"})
            return {}

        prompt = question_with_sources(state["question"], found.sources, found.notes)
        messages = [{"role": "system", "content": EXPLAIN}, *plain(state["history"]),
                    {"role": "user", "content": prompt}]
        text, status = "", "ok"
        try:
            async for piece in self.llm.stream(messages):
                text += piece
                send({"type": "token", "text": piece})
        except OpenAIError:
            log.exception("The model could not write the answer")
            piece = ("\n\n" if text else "") + MODEL_FAILED
            text, status = text + piece, "model_failed"
            send({"type": "token", "text": piece})

        cited, invented = check_citations(text, len(found.sources))
        if status == "ok" and (invented or not cited):
            status = "unverified"
        send({"type": "done", "text": text, "cited": cited, "status": status})
        return {}


def plain(history: list[dict]) -> list[dict]:
    """Keep only what the model needs. Old [1] marks pointed to other sources, so drop them."""
    return [{"role": m["role"], "content": re.sub(r"\s*\[[\d,\s]+\]", "", m["content"])}
            for m in history]


def questions_in_a_row(history: list[dict]) -> int:
    count = 0
    for message in reversed([m for m in history if m["role"] == "assistant"]):
        if message.get("status") != "asking":
            break
        count += 1
    return count


def read_json(text: str) -> dict:
    """Models sometimes wrap JSON in extra text, so read from the first { to the last }."""
    try:
        value = json.loads(text[text.index("{") : text.rindex("}") + 1])
        return value if isinstance(value, dict) else {}
    except ValueError:
        log.warning("The model did not return JSON: %.200s", text)
        return {}


def check_citations(text: str, available: int) -> tuple[list[int], list[int]]:
    """Split the [n] marks in an answer into real ones and ones the model made up."""
    groups = re.findall(r"\[([\d,\s]+)\]", text)
    numbers = sorted({int(n) for group in groups for n in re.findall(r"\d+", group)})
    return ([n for n in numbers if 1 <= n <= available],
            [n for n in numbers if not 1 <= n <= available])
