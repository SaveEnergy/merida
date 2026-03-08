from __future__ import annotations

import random
from dataclasses import dataclass

from merida.models import Fact, Query

ROOMS = [
    "Observatory",
    "Map Room",
    "Winter Garden",
    "Forge Hall",
    "Singing Gallery",
    "Tide Archive",
    "Falcon Loft",
    "Lantern Court",
]

LOCI = [
    "spiral staircase",
    "moonlit alcove",
    "stone pedestal",
    "window niche",
    "copper cabinet",
    "glass case",
    "arched balcony",
    "hidden drawer",
]

OWNERS = [
    "Elspeth",
    "Hamish",
    "Sorcha",
    "Callum",
    "Ailsa",
    "Rowan",
    "Morven",
    "Tavish",
]

ANCHORS = [
    "astrolabe",
    "crimson bow",
    "weather vane",
    "silver lantern",
    "wolf medallion",
    "violet compass",
    "oak flute",
    "raven crown",
]

ADJECTIVES = [
    "ember",
    "heather",
    "thistle",
    "mist",
    "river",
    "glen",
    "storm",
    "cinder",
]

ANIMALS = [
    "hawk",
    "otter",
    "stag",
    "wren",
    "fox",
    "seal",
    "lynx",
    "hart",
]


@dataclass(frozen=True)
class SyntheticWorld:
    facts: list[Fact]
    queries: list[Query]


def _codeword(rng: random.Random) -> str:
    return f"{rng.choice(ADJECTIVES)}-{rng.choice(ANIMALS)}"


def build_synthetic_world(seed: int = 7, fact_count: int = 12, queries_per_fact: int = 2) -> SyntheticWorld:
    rng = random.Random(seed)
    facts: list[Fact] = []
    queries: list[Query] = []

    for idx in range(fact_count):
        room = ROOMS[idx % len(ROOMS)]
        locus = LOCI[(idx * 3 + seed) % len(LOCI)]
        owner = OWNERS[(idx * 5 + seed) % len(OWNERS)]
        anchor = ANCHORS[(idx * 7 + seed) % len(ANCHORS)]
        answer = _codeword(rng)
        fact_id = f"fact-{idx:03d}"
        statement = (
            f"In the {room}, {owner} keeps the {anchor} at the {locus}; "
            f"its recall word is {answer}."
        )
        keywords = tuple(
            sorted(
                {
                    room.lower(),
                    locus.lower(),
                    owner.lower(),
                    anchor.lower(),
                    answer.lower(),
                }
            )
        )
        facts.append(
            Fact(
                fact_id=fact_id,
                room=room,
                locus=locus,
                owner=owner,
                anchor=anchor,
                answer=answer,
                statement=statement,
                keywords=keywords,
            )
        )

    for fact in facts:
        query_specs = [
            (
                f"What is the recall word for {fact.owner}'s {fact.anchor} in the {fact.room}?",
                (fact.room, fact.anchor, fact.owner),
            ),
            (
                f"When the agent revisits the {fact.locus} of the {fact.room}, "
                f"which recall word belongs to the {fact.anchor}?",
                (fact.room, fact.locus, fact.anchor),
            ),
            (
                f"The agent remembers {fact.owner}, the {fact.anchor}, and the {fact.room}. "
                f"What word should it recall?",
                (fact.owner, fact.anchor, fact.room),
            ),
        ]

        for query_idx, (prompt, distractors) in enumerate(query_specs[: max(1, queries_per_fact)]):
            queries.append(
                Query(
                    query_id=f"{fact.fact_id}-q{query_idx + 1}",
                    prompt=prompt,
                    target_fact_id=fact.fact_id,
                    expected_answer=fact.answer,
                    room_hint=fact.room,
                    distractors=tuple(str(item) for item in distractors),
                )
            )

    return SyntheticWorld(facts=facts, queries=queries)
