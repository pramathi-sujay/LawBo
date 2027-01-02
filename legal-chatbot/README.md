# LawBo

![The LawBo start page](docs/lawbo.png)

LawBo is a chatbot for Indian law. Describe a legal problem in plain words and find out what the
law says about it. Every answer
links to the exact sections it came from. If it can't find an answer, it says so.

I first built a legal chatbot during my AI internship with IBM SkillsBuild x CSRBOX in 2024. That
code was lost, so this is a fresh rebuild.

## Version 1

- **Chat about your problem.** LawBo asks a follow-up question when a missing fact matters.
- **Know your rights.** It explains the law simply, next to the text of each section it used.
- **Saved chats.** Come back to a conversation, or delete it.
- **Light and dark mode.** Switch at the bottom of the menu. LawBo remembers your choice.

It works best for police complaints (FIRs), cheque bounce and domestic violence.

**Planned for Version 2:** a report on how long similar court cases took, a map of court delays by
district, and document drafting.

## How it works

```
PREPARING THE LAW (once)
official PDFs -> split into sections -> cut into pieces -> Qdrant

ANSWERING A QUESTION (LangGraph)
understand --> ask a follow-up question
     |
     +-------> find the law --> explain it with citations
                    |
                    +---------> say "I couldn't find this"
```

1. **Understand.** Gemini reads the chat. It either asks for a missing fact or writes a search query.
2. **Find the law.** Sections named in the question come first. Qdrant then searches by meaning and
   by keywords together, and merges the two lists.
3. **Check.** If nothing is close enough, LawBo says so instead of guessing.
4. **Explain.** Gemini gets the five best sections and must cite them. The code then checks the
   citations and warns the reader if any are missing or made up.

| Part | Technology |
| --- | --- |
| Language model | Gemini |
| Workflow | LangGraph |
| Search | Qdrant, with MiniLM embeddings that run on your computer |
| API | FastAPI |
| Saved chats | PostgreSQL |
| Website | React and TypeScript |

## Run it

You need Python 3.11 or newer, Node.js 22 or newer, a PostgreSQL database
([Neon](https://neon.com) has a free one) and a
[Gemini API key](https://aistudio.google.com/apikey).

**1. Backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env             # Windows: copy .env.example .env
```

Put your Gemini key and database address in `.env`. Then build the search index, which takes a
minute or two, and start the API:

```bash
python -m app.ingest.run --index-only
uvicorn app.main:app --port 8000
```

**2. Website**, in a second terminal

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

The search index is kept in `backend/data/qdrant`. To use Qdrant Cloud instead, fill in
`QDRANT_URL` and `QDRANT_API_KEY`, then build the index again. With the local folder, stop the API
before you rebuild the index.

## The law it covers

The text comes from [India Code](https://indiacode.gov.in), the government's official site. The
2,012 sections are saved in `backend/data/sections.jsonl`.

| Act | Official copy dated |
| --- | --- |
| Bharatiya Nyaya Sanhita, 2023 (BNS) | 6 October 2025 |
| Bharatiya Nagarik Suraksha Sanhita, 2023 (BNSS) | 6 October 2025 |
| Bharatiya Sakshya Adhiniyam, 2023 (BSA) | 6 October 2025 |
| Negotiable Instruments Act, 1881 | not dated, includes changes up to 2018 |
| Constitution of India | May 2022 |
| Consumer Protection Act, 2019 | 1 September 2026 |
| Right to Information Act, 2005 | 18 November 2025 |
| Information Technology Act, 2000 | 27 June 2025 |
| Protection of Women from Domestic Violence Act, 2005 | 27 September 2026 |

To update an Act, change its address in `backend/app/resources/acts.json`, delete its file in
`backend/data/pdfs`, and run `python -m app.ingest.run`.

## Tests and search quality

```bash
cd backend
pytest
python -m eval.run
```

Set `TEST_DATABASE_URL` to an empty PostgreSQL database to include the saved chat tests.

`eval.run` asks questions with known answers and checks whether a right section is found:

| Questions | First result is right | Right section in the top five |
| --- | --- | --- |
| 56 used while tuning the search | 75% | 93% |
| 22 written afterwards | 50% | 91% |

It also refused all 6 unrelated questions, such as one about pizza. These scores measure the search
only, not the wording of Gemini's answers.

## Limits

- This is general information, not legal advice.
- It knows Acts only. It has no court judgments, state rules or local laws.
- There is no login. A random id in your browser links you to your chats, so clearing the
  browser's data means losing access to them.
