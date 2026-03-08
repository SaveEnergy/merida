from __future__ import annotations

import re
from dataclasses import dataclass

from merida.models import Fact, MemoryCard, Query, RetrievalTrace, SpatialScene
from merida.renderers import BaseRenderer

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "a",
    "an",
    "and",
    "at",
    "the",
    "to",
    "of",
    "for",
    "in",
    "is",
    "it",
    "its",
    "when",
    "what",
    "which",
    "word",
    "agent",
}


STRATEGY_NAME = "spatial-v1"
STRATEGY_DESCRIPTION = (
    "Weighted room, locus, owner, and anchor retrieval with a symbolic scene prompt."
)


@dataclass(frozen=True)
class RetrievalWeights:
    statement: float = 1.0
    room: float = 1.5
    locus: float = 1.3
    anchor: float = 1.3
    owner: float = 1.1
    retrieval: float = 0.8
    room_hint_bonus: float = 0.5


WEIGHTS = RetrievalWeights()


def tokenize(text: str) -> set[str]:
    return {token for token in TOKEN_RE.findall(text.lower()) if token not in STOPWORDS}


def _dice_score(query_tokens: set[str], candidate_tokens: set[str]) -> float:
    if not query_tokens or not candidate_tokens:
        return 0.0
    overlap = len(query_tokens & candidate_tokens)
    return (2 * overlap) / (len(query_tokens) + len(candidate_tokens))


def build_scene_prompt(fact: Fact) -> str:
    return (
        f"A memorable scene inside the {fact.room}. "
        f"The main spatial anchor is the {fact.locus}. "
        f"A single {fact.anchor} owned by {fact.owner} dominates the frame. "
        f"Encode the recall word {fact.answer} as a vivid symbolic motif. "
        f"Clear composition, memorable lighting, no written text."
    )


def build_retrieval_tokens(fact: Fact) -> tuple[str, ...]:
    return tuple(
        sorted(
            tokenize(fact.statement)
            | tokenize(fact.room)
            | tokenize(fact.locus)
            | tokenize(fact.owner)
            | tokenize(fact.anchor)
        )
    )


def score_card(query: Query, card: MemoryCard) -> float:
    query_tokens = tokenize(query.prompt)
    statement_tokens = tokenize(card.fact.statement)
    room_tokens = tokenize(card.fact.room)
    locus_tokens = tokenize(card.fact.locus)
    owner_tokens = tokenize(card.fact.owner)
    anchor_tokens = tokenize(card.fact.anchor)
    retrieval_tokens = set(card.retrieval_tokens)

    score = 0.0
    score += WEIGHTS.statement * _dice_score(query_tokens, statement_tokens)
    score += WEIGHTS.room * _dice_score(query_tokens, room_tokens)
    score += WEIGHTS.locus * _dice_score(query_tokens, locus_tokens)
    score += WEIGHTS.anchor * _dice_score(query_tokens, anchor_tokens)
    score += WEIGHTS.owner * _dice_score(query_tokens, owner_tokens)
    score += WEIGHTS.retrieval * _dice_score(query_tokens, retrieval_tokens)

    if query.room_hint.lower() == card.fact.room.lower():
        score += WEIGHTS.room_hint_bonus

    return score

def compile_spatial_memory(
    facts: list[Fact],
    renderer: BaseRenderer,
    seed: int = 7,
) -> list[MemoryCard]:
    cards: list[MemoryCard] = []
    for idx, fact in enumerate(facts):
        scene = SpatialScene(
            fact_id=fact.fact_id,
            room=fact.room,
            locus=fact.locus,
            anchor=fact.anchor,
            canonical_text=fact.statement,
            prompt=build_scene_prompt(fact),
            seed=seed + idx,
        )
        rendered_scene = renderer.render(scene)
        retrieval_tokens = build_retrieval_tokens(fact)
        cards.append(
            MemoryCard(
                fact=fact,
                scene=scene,
                rendered_scene=rendered_scene,
                retrieval_tokens=retrieval_tokens,
            )
        )
    return cards


@dataclass
class _ScoredFact:
    fact: Fact
    score: float


class TextBaselineMemory:
    name = "baseline"

    def __init__(self, facts: list[Fact]):
        self.index = [(fact, tokenize(fact.statement)) for fact in facts]

    def answer(self, query: Query) -> RetrievalTrace:
        query_tokens = tokenize(query.prompt)
        ranked: list[_ScoredFact] = []
        for fact, fact_tokens in self.index:
            score = _dice_score(query_tokens, fact_tokens)
            ranked.append(_ScoredFact(fact=fact, score=score))
        ranked.sort(key=lambda item: item.score, reverse=True)
        top = ranked[0]
        retrieved_ids = [item.fact.fact_id for item in ranked[:3]]
        predicted_answer = top.fact.answer
        return RetrievalTrace(
            query_id=query.query_id,
            strategy=self.name,
            expected_answer=query.expected_answer,
            predicted_answer=predicted_answer,
            retrieved_fact_ids=retrieved_ids,
            retrieval_score=top.score,
            correct=predicted_answer == query.expected_answer,
        )


class SpatialMemory:
    name = STRATEGY_NAME

    def __init__(self, cards: list[MemoryCard]):
        self.cards = cards

    def _score_card(self, query: Query, card: MemoryCard) -> float:
        return score_card(query, card)

    def answer(self, query: Query) -> RetrievalTrace:
        ranked: list[tuple[MemoryCard, float]] = []
        for card in self.cards:
            ranked.append((card, self._score_card(query, card)))
        ranked.sort(key=lambda item: item[1], reverse=True)
        top_card, top_score = ranked[0]
        retrieved_ids = [card.fact.fact_id for card, _ in ranked[:3]]
        return RetrievalTrace(
            query_id=query.query_id,
            strategy=self.name,
            expected_answer=query.expected_answer,
            predicted_answer=top_card.fact.answer,
            retrieved_fact_ids=retrieved_ids,
            retrieval_score=top_score,
            correct=top_card.fact.answer == query.expected_answer,
            notes=str(top_card.rendered_scene.media_path),
        )
