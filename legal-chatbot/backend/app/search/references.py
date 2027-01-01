"""Understand direct references such as "section 420 IPC" or "Article 21".

The IPC, CrPC and Evidence Act were replaced on 1 July 2024, but people still ask by the old
numbers. app/resources/old_to_new.json maps the common ones to the law in force today.
"""

import json
import re
from dataclasses import dataclass

from app.config import settings

OLD_CODES = {
    "ipc": ("Indian Penal Code", ["ipc", "indian penal code"]),
    "crpc": ("Code of Criminal Procedure", ["crpc", "cr.p.c", "code of criminal procedure"]),
    "iea": ("Indian Evidence Act", ["indian evidence act", "evidence act"]),
}
NUM = r"(\d{1,3}(?:-?[a-z]{1,2})?)(?:\s*\(\w+\))*"


@dataclass
class Reference:
    section_id: str


class ReferenceFinder:
    def __init__(self) -> None:
        folder = settings.resources_dir
        self.acts = json.loads((folder / "acts.json").read_text("utf-8"))
        self.old_to_new = json.loads((folder / "old_to_new.json").read_text("utf-8"))

    def find(self, query: str) -> tuple[list[Reference], list[str]]:
        """Return sections named in the query, plus notes to show the user."""
        text = query.lower()
        found: list[Reference] = []
        notes: list[str] = []

        for act in self.acts:
            for number in self._numbers_for(text, act["aliases"]):
                found.append(Reference(f"{act['id']}:{number}"))
        for number in re.findall(rf"\barticle\s+{NUM}", text):
            found.append(Reference(f"constitution:{clean(number)}"))

        for code, (name, aliases) in OLD_CODES.items():
            for number in self._numbers_for(text, aliases):
                entry = self.old_to_new[code].get(number)
                if entry is None:
                    notes.append(
                        f"The {name} was replaced on 1 July 2024. I don't have a mapping for its "
                        f"section {number}, so please check the new section number."
                    )
                elif entry["new"] is None:
                    notes.append(f"{name} section {number} ({entry['topic']}): {entry['note']}")
                else:
                    act_id, new = entry["new"].split(":")
                    label = f"{act_id.upper()} section {new}"
                    note = f"{name} section {number} ({entry['topic']}) is now {label}."
                    notes.append(note)
                    found.append(Reference(f"{act_id}:{clean(new.split('(')[0])}"))

        unique = {ref.section_id: ref for ref in reversed(found)}
        return list(reversed(unique.values())), notes

    @staticmethod
    def _numbers_for(text: str, aliases: list[str]) -> list[str]:
        name = "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True))
        patterns = [
            rf"\b{NUM}\s*(?:of\s+)?(?:the\s+)?(?:{name})\b",  # "420 IPC", "6 of the RTI Act"
            rf"\b(?:{name})\s*,?\s*(?:\d{{4}}\s*,?\s*)?(?:section|sec\.?|s\.|article|u/s)\s*{NUM}",
            rf"\b(?:{name})\s+{NUM}\b(?!\d)",  # "IPC 420"
        ]
        numbers = [clean(n) for p in patterns for n in re.findall(p, text)]
        return list(dict.fromkeys(numbers))


def clean(number: str) -> str:
    return number.replace("-", "").upper()
