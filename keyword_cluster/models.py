"""Data models shared across the package."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Keyword:
    """One imported keyword with optional metrics from an SEO export."""

    text: str
    volume: float = 0.0
    difficulty: float | None = None
    cpc: float | None = None
    url: str = ""
    position: float | None = None
    intent: str = "informational"
    intent_modifier: str = ""

    @property
    def normalized(self) -> str:
        return " ".join(self.text.lower().split())

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Keyword":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class Cluster:
    """A group of keywords that should be targeted by one page."""

    id: int
    name: str
    keywords: list[Keyword] = field(default_factory=list)
    total_volume: float = 0.0
    avg_difficulty: float | None = None
    avg_cpc: float | None = None
    intent_mix: dict = field(default_factory=dict)
    dominant_intent: str = "informational"
    page_type: str = "Pillar guide"
    slug: str = ""
    title_idea: str = ""
    priority: float = 0.0
    grade: str = "F"
    cannibalization: list = field(default_factory=list)
    near_duplicates: list = field(default_factory=list)

    @property
    def size(self) -> int:
        return len(self.keywords)

    @property
    def is_singleton(self) -> bool:
        return len(self.keywords) == 1

    def to_dict(self) -> dict:
        data = asdict(self)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Cluster":
        data = dict(data)
        data["keywords"] = [Keyword.from_dict(k) for k in data.get("keywords", [])]
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})
