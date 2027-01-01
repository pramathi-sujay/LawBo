"""Data pipeline:  download -> parse -> check -> chunk -> embed -> save.

    python -m app.ingest.run            # everything
    python -m app.ingest.run --only rti # one Act (the others keep their parsed sections)
    python -m app.ingest.run --index-only # rebuild the search index from saved sections
"""

import argparse
import json
import sys
from dataclasses import asdict

import httpx

from app.config import settings
from app.ingest.chunk import chunk_section
from app.ingest.parse import parse_act
from app.models import Section
from app.search.store import LawStore, load_sections


def download(act: dict) -> None:
    target = settings.data_dir / "pdfs" / f"{act['id']}.pdf"
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    response = httpx.get(act["url"], follow_redirects=True, timeout=120)
    response.raise_for_status()
    if not response.content.startswith(b"%PDF"):
        raise ValueError(f"{act['url']} did not return a PDF")
    target.write_bytes(response.content)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", help="Act ids from app/resources/acts.json")
    parser.add_argument("--index-only", action="store_true", help="Skip download and parsing")
    args = parser.parse_args()
    if args.index_only:
        return build_index(load_sections())

    acts = json.loads((settings.resources_dir / "acts.json").read_text("utf-8"))
    todo = [a for a in acts if not args.only or a["id"] in args.only]
    sections: list[Section] = []
    if args.only and settings.sections_path.exists():
        sections = [s for s in load_sections() if s.act_id not in args.only]

    failed = []
    for act in todo:
        try:
            download(act)
            parsed, report = parse_act(settings.data_dir / "pdfs" / f"{act['id']}.pdf", act)
        except (httpx.HTTPError, ValueError) as error:
            print(f"FAILED {act['id']}: {error}")
            failed.append(act["id"])
            continue
        sections += parsed
        gap = f", missing {report['missing']}" if report["missing"] else ""
        print(f"{act['id']}: {report['sections']} sections{gap}")

    if failed:
        print(f"Stopped before indexing: {', '.join(failed)} failed.")
        return 1

    with settings.sections_path.open("w", encoding="utf-8") as out:
        for section in sections:
            out.write(json.dumps(asdict(section), ensure_ascii=False) + "\n")

    return build_index(sections)


def build_index(sections: list[Section]) -> int:
    chunks = [c for s in sections for c in chunk_section(s)]
    LawStore().rebuild(chunks)
    print(f"Indexed {len(chunks)} chunks from {len(sections)} sections.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
