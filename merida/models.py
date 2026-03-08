from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


@dataclass(frozen=True)
class Fact:
    fact_id: str
    room: str
    locus: str
    owner: str
    anchor: str
    answer: str
    statement: str
    keywords: tuple[str, ...]


@dataclass(frozen=True)
class Query:
    query_id: str
    prompt: str
    target_fact_id: str
    expected_answer: str
    room_hint: str
    distractors: tuple[str, ...] = ()


@dataclass(frozen=True)
class SpatialScene:
    fact_id: str
    room: str
    locus: str
    anchor: str
    canonical_text: str
    prompt: str
    seed: int


@dataclass(frozen=True)
class RenderedScene:
    fact_id: str
    cache_key: str
    prompt: str
    seed: int
    media_path: Path
    metadata_path: Path
    source: Literal["mock", "bfl", "cache"]


@dataclass(frozen=True)
class MemoryCard:
    fact: Fact
    scene: SpatialScene
    rendered_scene: RenderedScene
    retrieval_tokens: tuple[str, ...]


@dataclass
class RetrievalTrace:
    query_id: str
    strategy: str
    expected_answer: str
    predicted_answer: str
    retrieved_fact_ids: list[str]
    retrieval_score: float
    correct: bool
    notes: str = ""


@dataclass
class VariantResult:
    name: str
    traces: list[RetrievalTrace] = field(default_factory=list)

    @property
    def total_queries(self) -> int:
        return len(self.traces)

    @property
    def correct_queries(self) -> int:
        return sum(1 for trace in self.traces if trace.correct)

    @property
    def accuracy(self) -> float:
        if not self.traces:
            return 0.0
        return self.correct_queries / self.total_queries


@dataclass
class RendererStats:
    cache_hits: int = 0
    cache_misses: int = 0
    remote_requests: int = 0


@dataclass
class ComparisonSummary:
    strategy_name: str
    strategy_description: str
    delta_accuracy: float
    strategy_wins: int
    baseline_wins: int
    ties: int
    status: str


@dataclass
class RunReport:
    run_id: str
    renderer: str
    world_seed: int
    fact_count: int
    query_count: int
    cache_hits: int
    cache_misses: int
    report_path: Path
    baseline: VariantResult
    spatial: VariantResult
    comparison: ComparisonSummary
