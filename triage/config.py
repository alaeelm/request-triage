"""Settings loaded from config.yaml (+ env overrides). Nothing here requires a code edit to change."""
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass
class Thresholds:
    classification: float
    reply: float

    def as_dict(self):
        return {"classification": self.classification, "reply": self.reply}


@dataclass
class Settings:
    batch_path: str
    knowledge_base_dir: str
    db_path: str
    model: Dict[str, Any]
    thresholds: Thresholds
    classification_weights: Dict[str, float]
    reply_weights: Dict[str, float]
    retrieval: Dict[str, float]
    lexicon: Dict[str, List[str]]
    embedding_cache_dir: str
    config_path: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)


def _num(v):
    f = float(v)
    return int(f) if f.is_integer() else f


def load_settings(path: Optional[Union[str, Path]] = None) -> Settings:
    path = Path(path or os.getenv("TRIAGE_CONFIG") or ROOT / "config.yaml").resolve()
    base = path.parent
    raw = yaml.safe_load(path.read_text())

    def rel(p):
        p = Path(p)
        if p.is_absolute():
            return str(p)
        # relative to the config file; fall back to the project root for shared assets
        return str(base / p if (base / p).exists() or not (ROOT / p).exists() else ROOT / p)

    lexicon = yaml.safe_load(Path(rel(raw["lexicon_path"])).read_text())
    th = raw["thresholds"]
    thresholds = Thresholds(
        classification=_num(os.getenv("TRIAGE_CLASSIFICATION_THRESHOLD", th["classification"])),
        reply=_num(os.getenv("TRIAGE_REPLY_THRESHOLD", th["reply"])),
    )
    return Settings(
        batch_path=rel(raw["batch_path"]),
        knowledge_base_dir=rel(raw["knowledge_base_dir"]),
        db_path=os.getenv("TRIAGE_DB_PATH") or rel(raw["db_path"]),
        model=dict(raw["model"]),
        thresholds=thresholds,
        classification_weights=dict(raw["classification_weights"]),
        reply_weights=dict(raw["reply_weights"]),
        retrieval=dict(raw["retrieval"]),
        lexicon={k: [p.lower() for p in v] for k, v in lexicon.items()},
        embedding_cache_dir=rel(raw.get("embedding_cache_dir", ".cache/fastembed")),
        config_path=str(path),
    )
