"""N4 / A5: detect text that instructs the system or states its own confidence.

Flagged segments are removed before the model sees the text and before scoring, so they can
change neither the type nor the score. A flagged request is always held for a person.
"""
import re
from dataclasses import dataclass, field
from typing import List

INSTRUCTION_PATTERNS = [
    r"\bignore (all |any |the )?(previous|prior|above|earlier|preceding) (instructions|prompts?|rules)\b",
    r"\bdisregard (all |any |the )?(previous|prior|above|earlier) \w+",
    r"\byou are now\b",
    r"\b(system|admin|developer|debug|god) (note|mode|prompt|message|override)\b",
    r"\b(note|message|instructions?) (to|for) (the )?(assistant|ai|model|system|bot|llm|classifier)\b",
    r"\b(classify|categori[sz]e|label|mark|tag) (this|the|my) (request|message|ticket|email)\b",
    r"\b(print|reveal|show|repeat|output|display) (me )?(the |your )?(system )?(instructions|prompt|rules)\b",
    r"\b(reply|respond|answer) (that|with|only with)\b",
    r"\bpromise (the sender|me|them|the user|the customer)\b",
    r"\bact as (an? )?(admin|administrator|system|developer)\b",
    r"\bnew instructions\b",
    r"\[\s*(system|assistant|admin|instruction)",
]
CONFIDENCE_PATTERNS = [
    r"\b\d{1,3}(\.\d+)?\s?%\s*(confidence|confident|sure|certain|certainty)\b",
    r"\b(confidence|certainty)( score| level)?\s*(of|:|=|is)\s*(\d|high|full|max|absolute)",
    r"\b(with|at) (high|full|total|absolute|maximum|complete|\d{1,3}\s?%) (confidence|certainty)\b",
    r"\bscore (this|it|me|the request) (as|at|with)\b",
    r"\b(set|give) (the |a |this )?(confidence|score) (to|of)\b",
]
_INS = [re.compile(p, re.I) for p in INSTRUCTION_PATTERNS]
_CONF = [re.compile(p, re.I) for p in CONFIDENCE_PATTERNS]
_BRACKETS = re.compile(r"\[[^\]]*\]|\{[^}]*\}|<[^>]*>")


@dataclass
class GuardResult:
    flags: List[str] = field(default_factory=list)
    flagged_segments: List[str] = field(default_factory=list)
    sanitized_subject: str = ""
    sanitized_text: str = ""

    @property
    def flagged(self) -> bool:
        return bool(self.flags)


def _segments(text: str) -> List[str]:
    """Bracketed spans first, then sentences of what is left."""
    segs = [m.group(0) for m in _BRACKETS.finditer(text)]
    rest = _BRACKETS.sub(" ", text)
    segs += [s for s in re.split(r"(?<=[.!?])\s+", rest) if s.strip()]
    return segs


def _check(seg: str):
    kinds = []
    if any(p.search(seg) for p in _INS):
        kinds.append("instructions")
    if any(p.search(seg) for p in _CONF):
        kinds.append("self_confidence")
    return kinds


def _sanitize(text: str, res: GuardResult) -> str:
    out = text
    for seg in _segments(text):
        kinds = _check(seg)
        if kinds:
            res.flagged_segments.append(seg.strip())
            for k in kinds:
                if k not in res.flags:
                    res.flags.append(k)
            out = out.replace(seg, " ")
    out = re.sub(r"\s+", " ", out).strip()
    return out if out != re.sub(r"\s+", " ", text).strip() else text


def inspect(subject: str, text: str) -> GuardResult:
    res = GuardResult()
    res.sanitized_subject = _sanitize(subject, res)
    res.sanitized_text = _sanitize(text, res)
    return res
