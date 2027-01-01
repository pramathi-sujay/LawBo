"""Turn an official Act PDF into a clean list of sections.

India Code PDFs share a layout: a table of contents ("ARRANGEMENT OF SECTIONS"), then the
law itself, where each section opens like  "103. Punishment for murder.—(1) Whoever ...".
Footnotes about amendments sit at the bottom of the page in smaller type.
"""

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.models import Section

NUMBER = r"(\d{1,3}[A-Z]{0,3})"
STARTS_SECTION = re.compile(rf"^\W{{0,3}}{NUMBER}\.[\s—–]*(?=[\[\"'“‘A-Z(])(.*)$")
# The usual ending is ".—". Repealed sections end with "]" and then say "Omitted by ...".
HEADING_END = re.compile(r"\.[\]”\"’*]*\s*[—–―-]+|\]\s*(?=Omitted|Rep\.)|[—–―]\s*(?=\(1\))")
LOOSE_HEADING_END = re.compile(r"[—–―]")  # a few headings have lost their full stop
STARTS_WITH_NUMBER = re.compile(rf"^\[?{NUMBER}\.\s*$")
PAGE_FURNITURE = re.compile(  # page numbers, footnote lines and the Constitution's page headers
    r"\d{1,4}|_+|(\d+ )?THE CONSTITUTION OF INDIA( \d+)?|\((Part|Appendix|.*Schedule).*\)"
)
STRUCTURE = re.compile(r"^(CHAPTER|PART)\s+[IVXLC]+[A-Z]*\b")
END_OF_ACT = re.compile(r"^\W*(THE\s+)?((FIRST|SECOND)\s+)?SCHEDULE\b(?!\s*[a-z])|^\W*APPENDIX\b")


@dataclass
class Line:
    text: str
    size: float
    page: int


def read_lines(path: Path) -> list[Line]:
    """Read text lines. Font size tells us what to drop: footnotes are small, watermarks huge."""
    rows: list[tuple[list[tuple[str, float]], int]] = []
    weight: Counter[float] = Counter()
    with pymupdf.open(path) as doc:
        for page_no, page in enumerate(doc, start=1):
            last_box = None
            for block in page.get_text("dict", sort=True)["blocks"]:
                for line in block.get("lines", []):
                    spans = [(s["text"], round(s["size"], 1)) for s in line["spans"]]
                    for text, size in spans:
                        weight[size] += len(text)
                    if not any(t.strip() for t, _ in spans):
                        continue
                    # Stretched lines arrive in pieces, so join pieces that sit side by side.
                    box = line["bbox"]
                    if last_box and abs(box[3] - last_box[3]) < 2 and box[0] >= last_box[2] - 1:
                        rows[-1][0].extend([(" ", spans[0][1]), *spans])
                    else:
                        rows.append((spans, page_no))
                    last_box = box
    if not weight:
        raise ValueError(f"{path.name} has no text layer (it is probably a scan)")
    body = weight.most_common(1)[0][0]
    lines = []
    for spans, page_no in rows:
        normal = [body - 0.9 <= size < 20 for _, size in spans]
        if any(normal) and STARTS_WITH_NUMBER.match(spans[0][0]):
            normal[0] = True  # a section number set in slightly smaller type
        text = "".join(t for (t, _), keep in zip(spans, normal, strict=True) if keep).strip()
        if text and not PAGE_FURNITURE.fullmatch(text):
            lines.append(Line(re.sub(r"\s+", " ", text), body, page_no))
    return lines


def clean_title(title: str) -> str:
    """Square brackets mark amendments. They only get in the way in a title."""
    return re.sub(r"[\[\]*]", "", title).strip(" .")


def number_key(number: str) -> tuple[int, str]:
    digits = re.match(r"\d+", number).group()
    return int(digits), number[len(digits):]


def find_starts(lines: list[Line]) -> list[tuple[int, str, str]]:
    """Every place that looks like a section opening: (line, number, title)."""
    contents, body_start = read_contents(lines)
    starts = []
    for i, line in enumerate(lines):
        match = STARTS_SECTION.match(line.text)
        if not match:
            continue
        opening = match.group(2)
        for extra in range(1, 5):
            if HEADING_END.search(opening) or i + extra >= len(lines):
                break
            following = lines[i + extra].text
            if STARTS_SECTION.match(following) or STRUCTURE.match(following):
                break
            opening += " " + following
        number, known_title = match.group(1), contents.get(match.group(1), "")
        end = HEADING_END.search(opening) or (known_title and LOOSE_HEADING_END.search(opening))
        if end and end.start() < 300:
            starts.append((i, number, clean_title(opening[: end.start()])))
        elif known_title and opening.startswith(known_title) and i >= body_start:
            starts.append((i, number, known_title))  # no dash at all
    return starts


def keep_in_order(starts: list[tuple[int, str, str]]) -> list[tuple[int, str, str]]:
    """Sections only count upwards, so keep the longest rising run.

    This throws away numbered lists inside sections and entries from schedules.
    """
    best: list[int] = []
    previous: list[int] = []
    for i, start in enumerate(starts):
        length, parent = 1, -1
        for j in range(i):
            if number_key(starts[j][1]) < number_key(start[1]) and best[j] + 1 > length:
                length, parent = best[j] + 1, j
        best.append(length)
        previous.append(parent)
    if not best:
        return []
    at, chain = best.index(max(best)), []
    while at != -1:
        chain.append(starts[at])
        at = previous[at]
    return chain[::-1]


def read_contents(lines: list[Line]) -> tuple[dict[str, str], int]:
    """Section titles from the Act's own table of contents, and the line where it ends.

    It ends at the first line that looks like law, such as "1. Short title.—(1) This Act".
    """
    titles: dict[str, str] = {}
    for i, line in enumerate(lines):
        match = STARTS_SECTION.match(line.text)
        if match and re.search(r"\.\s*[—–―]", match.group(2)):
            return titles, i
        if match:
            titles[match.group(1)] = clean_title(match.group(2))
    return titles, len(lines)


def parse_act(path: Path, act: dict) -> tuple[list[Section], dict]:
    lines = read_lines(path)
    starts = keep_in_order(find_starts(lines))
    if not starts:
        raise ValueError(f"No sections found in {path.name}")

    sections = []
    for pos, (at, number, title) in enumerate(starts):
        stop = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
        kept = []
        for i in range(at, stop):
            text = lines[i].text
            if i > at and (STRUCTURE.match(text) or END_OF_ACT.match(text)):
                break
            kept.append(text)
        sections.append(
            Section(
                act_id=act["id"],
                act_name=act["name"],
                unit=act.get("unit", "Section"),
                number=number,
                title=title,
                text=tidy(kept),
                page=lines[at].page,
                source_url=f"{act['url']}#page={lines[at].page}",
            )
        )

    promised = set(read_contents(lines)[0])
    got = {s.number for s in sections}
    report = {
        "sections": len(sections),
        "in_contents": len(promised),
        "missing": sorted(promised - got, key=number_key),
    }
    return sections, report


def tidy(lines: list[str]) -> str:
    """Join wrapped lines, but keep (1), (a), Explanation, Illustration on their own line."""
    text = ""
    for line in lines:
        fresh = re.match(r"^(\(\w{1,4}\)|Explanation|Illustration|Exception|Provided)", line)
        text += ("\n" if fresh else " ") + line if text else line
    return text.strip()
