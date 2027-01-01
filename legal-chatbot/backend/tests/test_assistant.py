import asyncio
import json

import pytest
from openai import OpenAIError

from app.assistant.graph import (
    MAX_QUESTIONS_IN_A_ROW,
    Assistant,
    check_citations,
    plain,
    read_json,
)

SEARCH = '{"action": "search", "query": "punishment for theft of movable property"}'
ASK = '{"action": "ask", "question": "Have you gone to the police?"}'


class FakeGemini:
    def __init__(self, plan=SEARCH, answer="Theft is a crime [1].", available=True, fail=False):
        self.plan, self.answer, self.available, self.fail = plan, answer, available, fail
        self.planned, self.explained = [], []

    async def complete(self, messages):
        self.planned.append(messages)
        return self.plan

    async def stream(self, messages):
        self.explained.append(messages)
        yield self.answer[:6]
        if self.fail:
            raise OpenAIError("down")
        yield self.answer[6:]


@pytest.fixture
def ask(retriever):
    def run(llm, question="someone stole my phone", history=()):
        async def collect():
            return [e async for e in Assistant(retriever, llm).reply(question, list(history))]
        return asyncio.run(collect())
    return run


def test_finds_the_law_then_explains_it(ask):
    events = ask(FakeGemini())
    assert events[0]["type"] == "sources" and events[0]["sources"][0]["section_id"] == "bns:303"
    assert "".join(e["text"] for e in events if e["type"] == "token") == "Theft is a crime [1]."
    assert events[-1]["cited"] == [1] and events[-1]["status"] == "ok"


def test_asks_a_follow_up_question(ask):
    llm = FakeGemini(plan=ASK)
    events = ask(llm)
    assert events[-1]["status"] == "asking"
    assert events[-1]["text"] == "Have you gone to the police?"
    assert llm.explained == []


def test_stops_asking_after_the_limit(ask):
    history = [
        {"role": "user", "content": "theft"},
        {"role": "assistant", "content": "When?", "status": "asking"},
    ] * MAX_QUESTIONS_IN_A_ROW
    llm = FakeGemini(plan=ASK)
    question = "dishonestly takes movable property"
    assert ask(llm, question, history)[-1]["status"] == "ok"
    assert "asked enough" in llm.planned[0][0]["content"]


def test_uses_earlier_messages(ask):
    llm = FakeGemini()
    ask(llm, "yes, yesterday", [{"role": "user", "content": "my phone was stolen"}])
    assert {"role": "user", "content": "my phone was stolen"} in llm.planned[0]
    assert {"role": "user", "content": "my phone was stolen"} in llm.explained[0]


def test_says_it_does_not_know(ask):
    llm = FakeGemini(plan=json.dumps({"action": "search", "query": "best pizza near palace"}))
    assert ask(llm)[-1]["status"] == "not_found"
    assert llm.explained == []


@pytest.mark.parametrize("answer", ["Theft is legal [9].", "Theft is a crime."])
def test_flags_missing_or_invented_citations(ask, answer):
    assert ask(FakeGemini(answer=answer))[-1]["status"] == "unverified"


def test_works_without_a_key_and_when_gemini_fails(ask):
    question = "dishonestly takes movable property"
    assert ask(FakeGemini(available=False), question)[-1]["status"] == "no_model"
    assert ask(FakeGemini(fail=True), question)[-1]["status"] == "model_failed"


def test_helpers():
    assert read_json('```json\n{"action": "ask"}\n```') == {"action": "ask"}
    assert read_json("no json here") == {}
    assert check_citations("a [1], b [2, 7] and c [1][3]", 3) == ([1, 2, 3], [7])
    assert plain([{"role": "assistant", "content": "Yes [1, 2].", "status": "ok"}]) == [
        {"role": "assistant", "content": "Yes."}
    ]
