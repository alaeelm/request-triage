"""Approved content: KB files with audience front matter, split into ## passages."""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import yaml

STYLE_FILE = "reply-style.md"


@dataclass
class KBFile:
    name: str
    title: str
    audience: str
    sha256: str


@dataclass
class Passage:
    id: str
    file: str
    title: str
    heading: str
    text: str
    audience: str

    def as_dict(self):
        return {"id": self.id, "file": self.file, "heading": self.heading, "text": self.text,
                "audience": self.audience}


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def _front_matter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, text[m.end():]


class KnowledgeBase:
    def __init__(self, files: List[KBFile], passages: List[Passage], style_rules: str):
        self.files = files
        self.passages = passages
        self.style_rules = style_rules
        self._by_id: Dict[str, Passage] = {p.id: p for p in passages}

    def get(self, pid: str) -> Passage:
        return self._by_id[pid]

    def passages_for(self, group: str) -> List[Passage]:
        return [p for p in self.passages if p.audience in (group, "both")]


def load_kb(directory) -> KnowledgeBase:
    files, passages, style = [], [], ""
    for path in sorted(Path(directory).glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        meta, body = _front_matter(raw)
        audience = str(meta.get("audience", "both")).strip().lower()
        title = meta.get("title", path.stem)
        files.append(KBFile(path.name, title, audience, hashlib.sha256(raw.encode()).hexdigest()))
        if path.name == STYLE_FILE:
            style = body.strip()
            continue
        sections = re.split(r"^## +", body, flags=re.M)[1:]
        for sec in sections:
            heading, _, text = sec.partition("\n")
            heading = heading.strip()
            passages.append(Passage(f"{path.stem}#{slug(heading)}", path.name, title, heading,
                                    text.strip(), audience))
    return KnowledgeBase(files, passages, style)
