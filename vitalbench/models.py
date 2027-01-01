from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
import uuid


@dataclass(frozen=True)
class TestSpec:
    id: str
    title: str
    category: str
    profiles: tuple[str, ...]
    score_metric: str | None = None
    baseline: float | None = None
    direction: str = "higher"
    weight: float = 1.0
    implemented: bool = True
    note: str = ""
    score_group: str = "SYSTEM"


@dataclass
class TestResult:
    test_id: str
    status: str
    metrics: dict[str, Any] = field(default_factory=dict)
    message: str = ""
    duration_s: float = 0.0

    @property
    def has_score(self) -> bool:
        return self.status == "PASS" and bool(self.metrics)


@dataclass
class RunSummary:
    run_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    profile: str = "quick"
    results: list[TestResult] = field(default_factory=list)
    score: float | None = None
    coverage: float = 0.0
    scored_tests: int = 0

