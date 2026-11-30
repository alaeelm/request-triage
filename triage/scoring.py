"""N3 / N6: scores computed in code from observable signals. Never from the model."""
import re
from dataclasses import dataclass
from typing import Dict, List

TYPES = ("Inquiry", "Suggestion", "Case")


@dataclass
class Score:
    total: int
    breakdown: List[dict]


def _words(text: str) -> List[str]:
    return re.findall(r"[A-Za-z0-9'’]+", text)


def _norm(text: str) -> str:
    return " " + re.sub(r"\s+", " ", text.lower().replace("’", "'")) + " "


def match_phrases(text: str, phrases: List[str]) -> List[str]:
    t = _norm(text)
    found = []
    for p in phrases:
        if re.search(r"(?<![a-z0-9'])" + re.escape(p) + r"(?![a-z0-9'])", t) and p not in found:
            found.append(p)
    return found


def _finish(parts: List[dict]) -> Score:
    raw = sum(p["contribution"] for p in parts)
    total = int(round(max(0.0, min(100.0, raw))))
    if round(raw, 2) != total:
        clamped = raw < 0 or raw > 100
        parts.append({"signal": "clamp" if clamped else "rounding", "value": {"raw": round(raw, 2)},
                      "contribution": round(total - raw, 2)})
    for p in parts:
        p["contribution"] = round(p["contribution"], 2)
    return Score(total, parts)


# ---------------------------------------------------------------- S1 classification
def classification_score(subject: str, text: str, type_: str, lexicon: Dict[str, List[str]],
                         w: Dict[str, float]) -> Score:
    full = f"{subject}\n{text}"
    own = match_phrases(full, lexicon.get(type_, []))
    others = []
    for t in TYPES:
        if t != type_:
            others += [p for p in match_phrases(full, lexicon.get(t, [])) if p not in own and p not in others]
    subj_own = match_phrases(subject, lexicon.get(type_, []))
    n_words = len(_words(text))

    parts = [
        {"signal": "own_phrases", "value": {"type": type_, "matched": own, "count": len(own)},
         "contribution": w["own"] * min(len(own), w["own_saturation"]) / w["own_saturation"]},
        {"signal": "subject_support", "value": {"matched": subj_own},
         "contribution": w["subject"] if subj_own else 0.0},
        {"signal": "competing_phrases", "value": {"matched": others, "count": len(others)},
         "contribution": -w["competing"] * min(len(others), w["competing_saturation"]) / w["competing_saturation"]},
        {"signal": "text_length", "value": {"words": n_words},
         "contribution": w["length"] * min(n_words / w["full_length_words"], 1.0)},
    ]
    subtotal = sum(p["contribution"] for p in parts)
    cap = 0.0
    if n_words < w["min_words"] and subtotal > w["short_cap"]:
        cap = w["short_cap"] - subtotal
    parts.append({"signal": "short_text_cap",
                  "value": {"words": n_words, "min_words": w["min_words"], "cap": w["short_cap"],
                            "applied": cap != 0.0},
                  "contribution": cap})
    return _finish(parts)


_SCORE_TALK = re.compile(r"\d+(\.\d+)?\s?%|\bconfiden\w*|\bscor\w*|\bcertain\w*|\bprobab\w*", re.I)


def clean_reason(reason: str, type_: str, evidence: str) -> str:
    """Remove every sentence that talks about a score or a confidence."""
    sentences = re.split(r"(?<=[.!?])\s+", (reason or "").strip())
    kept = [s for s in sentences if s and not _SCORE_TALK.search(s)]
    out = " ".join(kept).strip()
    out = re.sub(r"\(\s*\)", "", out).strip()
    return out or f'Classified as {type_} based on: "{evidence}"'


# ---------------------------------------------------------------- S2 reply
MONTHS = "january february march april may june july august september october november december".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
UNIT = r"(?:\s?(?:%|cu\b|working days?|days?|weeks?|months?|years?|hours?|minutes?|per year|each))?"
_DETAIL = re.compile(
    r"\b\d{1,2}:\d{2}\b"
    r"|\b\d+(?:[.,]\d+)?" + UNIT +
    r"|\b(?:" + "|".join(MONTHS + DAYS) + r")\b",
    re.I,
)
PROMISE_PATTERNS = [
    r"\bwe(?:'ll| will| shall| can| are going to) (?:\w+ )?(?:refund|reimburse)",
    r"\byou(?:'ll| will) (?:get|receive|be given|have) (?:a |an )?(?:\d+\s?% )?(?:discount|exception|waiver)",
    r"\b(?:we|i)(?:'ll| will| can| could) (?:make|grant|give you) (?:an? )?(?:exception|discount|waiver)",
    r"\bas an exception\b",
    r"\bguarantee",
    r"\b(?:waive|waived)\b",
    r"\bwe (?:will|'ll) refund\b",
]
_PROMISE = [re.compile(p, re.I) for p in PROMISE_PATTERNS]
SIGNATURE = {"affiliated": "Member Services", "non-affiliated": "Information Desk"}
STOPWORDS = set("""a an and are as at be by for from how i in is it my of on or the to what when where who why with
your you me about do does can our we this that and question hello thanks""".split())


def extract_details(text: str) -> List[str]:
    return [m.group(0).strip() for m in _DETAIL.finditer(re.sub(r"\[\d+\]", "", text))]


def _detail_key(d: str) -> str:
    d = d.lower().strip()
    d = re.sub(r"\s+", " ", d)
    d = re.sub(r"(day|week|month|year|hour|minute)s\b", r"\1", d)
    return d


def detail_supported(detail: str, source: str) -> bool:
    src = _detail_key(source)
    key = _detail_key(detail)
    if key in src:
        return True
    num = re.match(r"[\d:.,]+", key)
    # a bare number with a unit is supported if the number appears with the same unit
    return bool(num) and key == num.group(0) and re.search(r"(?<![\d:])" + re.escape(key) + r"(?![\d:])", src) is not None


def unsupported_details(statement: str, sources: List[str]) -> List[str]:
    src = " \n ".join(sources)
    return [d for d in extract_details(statement) if not detail_supported(d, src)]


def find_promises(text: str) -> List[str]:
    return [m.group(0) for p in _PROMISE for m in [p.search(text)] if m]


def _stem(w: str) -> str:
    return w.lower()[:5]


def reply_score(body: str, text: str, passages: List[dict], subject: str, group: str,
                w: Dict[str, float], min_dense: float) -> Score:
    # passages_found
    best = max([p.get("dense", 0.0) for p in passages], default=0.0)
    span = max(w["good_dense"] - min_dense, 1e-6)
    strength = max(0.0, min(1.0, (best - min_dense) / span)) if passages else 0.0
    # grounded_details
    src = " \n ".join(p["text"] for p in passages)
    details = extract_details(body)
    grounded = [d for d in details if detail_supported(d, src)]
    ratio = (len(grounded) / len(details)) if details else 0.5
    # subject_coverage
    subj_words = [x for x in re.findall(r"[a-z]+", subject.lower()) if x not in STOPWORDS]
    body_stems = {_stem(x) for x in re.findall(r"[a-z]+", body.lower())}
    covered = [x for x in subj_words if _stem(x) in body_stems]
    cov = (len(covered) / len(subj_words)) if subj_words else 1.0
    # style
    n_words = len(_words(re.sub(r"\[\d+\]", "", text)))
    checks = {
        "greeting": text.lstrip().startswith("Hello,"),
        "under_150_words": n_words < 150,
        "signature": text.rstrip().endswith(SIGNATURE[group]),
        "no_promise": not find_promises(text),
    }
    parts = [
        {"signal": "passages_found", "value": {"count": len(passages), "best_dense": round(best, 4)},
         "contribution": w["passages"] * strength},
        {"signal": "grounded_details", "value": {"details": details, "grounded": grounded},
         "contribution": w["details"] * ratio},
        {"signal": "subject_coverage", "value": {"subject_words": subj_words, "covered": covered},
         "contribution": w["coverage"] * cov},
        {"signal": "style", "value": dict(checks, words=n_words),
         "contribution": w["style"] * sum(1 for k in checks if checks[k]) / len(checks)},
    ]
    return _finish(parts)
