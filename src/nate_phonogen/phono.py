# -*- coding: utf-8 -*-
"""
Created on 2026-07-21T21:26:39-04:00

@author: nate
"""
from __future__ import annotations

import json
import math
import random
import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from enum import StrEnum
from itertools import pairwise
from typing import Sequence

VOWELS = frozenset("aeiouy")
VOWEL_RUN = re.compile(r"[aeiouy]+")
VOWEL_LIGATURES = str.maketrans({"æ": "a", "œ": "o"})
PARTS_VERSION = 1


@dataclass(frozen=True)
class WeightedPart:
    text: str
    weight: float = 1.0


@dataclass(frozen=True)
class CorpusParts:
    starts: tuple[WeightedPart, ...]
    middles: tuple[WeightedPart, ...]
    ends: tuple[WeightedPart, ...]
    words: frozenset[str]

    def to_json(self) -> str:
        data = {
            "version": PARTS_VERSION,
            "starts": [asdict(part) for part in self.starts],
            "middles": [asdict(part) for part in self.middles],
            "ends": [asdict(part) for part in self.ends],
            "words": sorted(self.words),
        }
        return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"

    @classmethod
    def from_json(cls, text: str) -> CorpusParts:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object containing word parts.")
        version = data.get("version")
        if type(version) is not int or version != PARTS_VERSION:
            raise ValueError(f"Unsupported word parts version {version!r}.")

        def read_group(group: str) -> tuple[WeightedPart, ...]:
            rows = data.get(group)
            if not isinstance(rows, list) or not rows:
                raise ValueError(f"Expected a nonempty '{group}' array.")

            parts = []
            for index, row in enumerate(rows):
                location = f"{group}[{index}]"
                if not isinstance(row, dict):
                    raise ValueError(f"Expected an object at {location}.")
                part = row.get("text")
                if not isinstance(part, str) or not part.isalpha():
                    raise ValueError(f"Invalid part text at {location}.")

                weight = row.get("weight")
                try:
                    value = float(weight) if type(weight) in (int, float) else 0.0
                except OverflowError:
                    value = math.inf
                if not math.isfinite(value) or value <= 0:
                    raise ValueError(f"Invalid part weight at {location}.")
                parts.append(WeightedPart(part, value))

            if not math.isfinite(sum(part.weight for part in parts)):
                raise ValueError(f"Part weights in '{group}' are too large.")
            return tuple(parts)

        words = data.get("words")
        if not isinstance(words, list) or any(
            not isinstance(word, str) or not word for word in words
        ):
            raise ValueError("Expected a 'words' array containing source vocabulary.")

        return cls(
            starts=read_group("starts"),
            middles=read_group("middles"),
            ends=read_group("ends"),
            words=frozenset(word.casefold() for word in words),
        )


@dataclass(frozen=True)
class Candidate:
    name: str
    pattern: str
    prefix: str | None
    root: str
    suffix: str | None
    score: float

    @property
    def normalized(self) -> str:
        return self.name.casefold()


class Pattern(StrEnum):
    PSEUDOWORD = "pseudoword"
    PREFIX_ROOT = "prefix-root"
    ROOT_SEMANTIC = "root-semantic"
    PREFIX_ROOT_MORPH = "prefix-root-morph"
    ROOT_MORPH = "root-morph"


PREFIXES = (
    WeightedPart("aero"),
    WeightedPart("astro"),
    WeightedPart("chrono"),
    WeightedPart("cryo"),
    WeightedPart("hydro"),
    WeightedPart("luma"),
    WeightedPart("nano"),
    WeightedPart("neuro"),
    WeightedPart("quant"),
    WeightedPart("tele"),
)

SEMANTIC_SUFFIXES = (
    WeightedPart("beacon"),
    WeightedPart("bridge"),
    WeightedPart("core"),
    WeightedPart("field"),
    WeightedPart("forge"),
    WeightedPart("gate"),
    WeightedPart("loom"),
    WeightedPart("relay"),
    WeightedPart("shift"),
    WeightedPart("stone"),
    WeightedPart("vault"),
    WeightedPart("well"),
)

MORPHOLOGICAL_SUFFIXES = (
    WeightedPart("ar"),
    WeightedPart("en"),
    WeightedPart("ex"),
    WeightedPart("ia"),
    WeightedPart("ian"),
    WeightedPart("ion"),
    WeightedPart("is"),
    WeightedPart("or"),
    WeightedPart("um"),
)

ONSETS = (
    WeightedPart("", 0.35),
    WeightedPart("b"),
    WeightedPart("br", 0.65),
    WeightedPart("c", 0.75),
    WeightedPart("cl", 0.45),
    WeightedPart("d"),
    WeightedPart("dr", 0.65),
    WeightedPart("f", 0.8),
    WeightedPart("fl", 0.45),
    WeightedPart("g", 0.8),
    WeightedPart("gl", 0.45),
    WeightedPart("gr", 0.55),
    WeightedPart("k", 0.8),
    WeightedPart("l"),
    WeightedPart("m"),
    WeightedPart("n"),
    WeightedPart("p", 0.8),
    WeightedPart("pr", 0.55),
    WeightedPart("r"),
    WeightedPart("s"),
    WeightedPart("st", 0.65),
    WeightedPart("t"),
    WeightedPart("tr", 0.65),
    WeightedPart("v", 0.75),
    WeightedPart("z", 0.25),
)

NUCLEI = (
    WeightedPart("a", 1.1),
    WeightedPart("e", 1.2),
    WeightedPart("i"),
    WeightedPart("o", 1.1),
    WeightedPart("u", 0.55),
    WeightedPart("ai", 0.25),
    WeightedPart("ea", 0.2),
    WeightedPart("io", 0.2),
    WeightedPart("oa", 0.15),
)

CODAS = (
    WeightedPart("", 0.75),
    WeightedPart("l"),
    WeightedPart("m", 0.7),
    WeightedPart("n", 1.1),
    WeightedPart("r"),
    WeightedPart("s", 0.65),
    WeightedPart("t", 0.8),
    WeightedPart("x", 0.2),
    WeightedPart("nd", 0.4),
    WeightedPart("nt", 0.4),
    WeightedPart("rk", 0.3),
    WeightedPart("th", 0.3),
)

KNOWN_WORDS = (
    "atlas",
    "beacon",
    "crystal",
    "docker",
    "dragon",
    "falcon",
    "blazer",
    "phaser",
    "maxxed",
    "rassen",
    "daemon",
    "galley",
    "kernel",
    "matrix",
    "oracle",
    "python",
    "quantum",
    "signal",
    "tensor",
    "vector",
    "tarantul",
)


def vowel_spelling(text: str) -> str:
    """Fold Latin vowel marks while keeping positions in the original spelling."""
    if text.isascii():
        return text
    return "".join(unicodedata.normalize("NFD", char)[0] for char in text).translate(
        VOWEL_LIGATURES
    )


def learn_corpus_parts(text: str) -> CorpusParts:
    """Learn weighted syllable fragments using the vocabulary in a text."""
    normalized = unicodedata.normalize("NFC", text).lower()
    words = set(re.findall(r"[^\W\d_]+", normalized))
    nuclei_by_word = {
        word: tuple(VOWEL_RUN.finditer(vowel_spelling(word)))
        for word in words
        if len(word) >= 2 and word.isalpha()
    }
    onsets = {
        word[: nuclei[0].start()] for word, nuclei in nuclei_by_word.items() if nuclei
    }
    all_parts: Counter[str] = Counter()
    starts: Counter[str] = Counter()
    middles: Counter[str] = Counter()
    ends: Counter[str] = Counter()

    for word, nuclei in nuclei_by_word.items():
        if not nuclei:
            continue

        parts = []
        start = 0
        for left, right in pairwise(nuclei):
            # Prefer the longest cluster also seen at a word start. Leave one
            # consonant with the next vowel when no such onset was observed.
            onset_end = right.start()
            boundary = next(
                (
                    index
                    for index in range(max(left.end(), onset_end - 3), onset_end)
                    if word[index:onset_end] in onsets
                ),
                onset_end - 1,
            )
            parts.append(word[start:boundary])
            start = boundary
        parts.append(word[start:])

        all_parts.update(set(parts))
        if len(parts) > 1:
            starts[parts[0]] += 1
            middles.update(set(parts[1:-1]))
            ends[parts[-1]] += 1

    if len(all_parts) < 2:
        raise ValueError(
            "The input needs at least two distinct vowel-containing parts."
        )

    def weighted_parts(counts: Counter[str]) -> tuple[WeightedPart, ...]:
        return tuple(
            WeightedPart(part, count**0.5) for part, count in sorted(counts.items())
        )

    return CorpusParts(
        starts=weighted_parts(starts or all_parts),
        middles=weighted_parts(middles or all_parts),
        ends=weighted_parts(ends or all_parts),
        words=frozenset(word.casefold() for word in words),
    )


def weighted_pick(
    rng: random.Random,
    choices: Sequence[WeightedPart],
) -> str:
    return rng.choices(
        choices,
        weights=[item.weight for item in choices],
        k=1,
    )[0].text


def make_root(rng: random.Random) -> str:
    syllables = rng.randint(1, 2)
    root = "".join(
        weighted_pick(rng, ONSETS)
        + weighted_pick(rng, NUCLEI)
        + weighted_pick(rng, CODAS)
        for _ in range(syllables)
    )

    root = re.sub(r"([aeiou])\1+", r"\1", root)
    root = re.sub(r"([^aeiou])\1{2,}", r"\1\1", root)

    return root if len(root) >= 3 else root + "n"


def join_parts(*parts: str | None) -> str:
    result = ""

    for part in parts:
        if not part:
            continue

        if not result:
            result = part
            continue

        if result[-1] == part[0]:
            part = part[1:]
        elif result[-1] in VOWELS and part[0] in VOWELS:
            part = part[1:]

        result += part

    return result


def vowel_ratio(text: str) -> float:
    return sum(char in VOWELS for char in text) / len(text)


def max_consonant_run(text: str) -> int:
    return max(
        (len(run) for run in re.findall(r"[^aeiouy]+", text)),
        default=0,
    )


def alternation_ratio(text: str) -> float:
    if len(text) < 2:
        return 0.0

    changes = sum(
        (left in VOWELS) != (right in VOWELS)
        for left, right in zip(text, text[1:])
    )
    return changes / (len(text) - 1)


def known_word_similarity(name: str) -> float:
    return max(
        SequenceMatcher(None, name, word).ratio()
        for word in KNOWN_WORDS
    )


def score_name(name: str) -> float:
    name = vowel_spelling(name)
    score = 0.0

    score -= abs(len(name) - 8) * 0.25
    score -= abs(vowel_ratio(name) - 0.42) * 4.0
    score -= max(0, max_consonant_run(name) - 2) * 1.1
    score += alternation_ratio(name) * 1.2

    similarity = known_word_similarity(name)
    if similarity >= 0.90:
        score -= 7.0
    elif similarity >= 0.80:
        score -= 3.0
    elif similarity >= 0.70:
        score -= 1.0

    return score


def generate_candidate(rng: random.Random) -> Candidate:
    root = make_root(rng)

    pattern = rng.choices(
        list(Pattern),
        weights=[0.20, 0.20, 0.25, 0.15, 0.20],
        k=1,
    )[0]

    prefix: str | None = None
    suffix: str | None = None

    if pattern == Pattern.PSEUDOWORD:
        name = root

    elif pattern == Pattern.PREFIX_ROOT:
        prefix = weighted_pick(rng, PREFIXES)
        name = join_parts(prefix, root)

    elif pattern == Pattern.ROOT_SEMANTIC:
        suffix = weighted_pick(rng, SEMANTIC_SUFFIXES)
        name = join_parts(root, suffix)

    elif pattern == Pattern.PREFIX_ROOT_MORPH:
        prefix = weighted_pick(rng, PREFIXES)
        suffix = weighted_pick(rng, MORPHOLOGICAL_SUFFIXES)
        name = join_parts(prefix, root, suffix)

    else:
        suffix = weighted_pick(rng, MORPHOLOGICAL_SUFFIXES)
        name = join_parts(root, suffix)

    return Candidate(
        name=name.capitalize(),
        pattern=pattern.value,
        prefix=prefix,
        root=root,
        suffix=suffix,
        score=score_name(name),
    )


def generate_corpus_candidate(
    rng: random.Random, parts: CorpusParts
) -> Candidate | None:
    prefix = weighted_pick(rng, parts.starts)
    middle = weighted_pick(rng, parts.middles) if rng.random() < 0.65 else ""
    suffix = weighted_pick(rng, parts.ends)
    if prefix == suffix or middle in (prefix, suffix):
        return None

    root = prefix + middle
    name = root + suffix

    return Candidate(
        name=name.capitalize(),
        pattern=Pattern.PSEUDOWORD.value,
        prefix=prefix,
        root=root,
        suffix=suffix,
        score=score_name(name),
    )


def is_valid(candidate: Candidate) -> bool:
    name = candidate.normalized
    spelling = vowel_spelling(name)

    return (
        5 <= len(name) <= 14
        and name.isalpha()
        and 0.25 <= vowel_ratio(spelling) <= 0.62
        and max_consonant_run(spelling) <= 3
        and re.search(r"[aeiouy]{3,}", spelling) is None
    )


def similarity_key(name: str) -> str:
    """
    Cheap approximate signature.

    Collapses vowels and repeated consonants so that names like
    Kelar, Kelor, and Keelar land in the same rough family.
    """
    normalized = vowel_spelling(name.casefold())
    normalized = VOWEL_RUN.sub("V", normalized)
    normalized = re.sub(r"(.)\1+", r"\1", normalized)
    return normalized


def select_diverse(
    candidates: Sequence[Candidate],
    *,
    count: int,
    max_per_prefix: int = 2,
    max_per_suffix: int = 2,
    max_per_pattern: int | None = None,
) -> list[Candidate]:
    prefix_counts: Counter[str] = Counter()
    suffix_counts: Counter[str] = Counter()
    pattern_counts: Counter[str] = Counter()
    seen_roots: set[str] = set()
    seen_signatures: set[str] = set()

    selected: list[Candidate] = []

    for candidate in sorted(
        candidates,
        key=lambda item: item.score,
        reverse=True,
    ):
        if candidate.root in seen_roots:
            continue

        signature = similarity_key(candidate.name)
        if signature in seen_signatures:
            continue

        if (
            candidate.prefix is not None
            and prefix_counts[candidate.prefix] >= max_per_prefix
        ):
            continue

        if (
            candidate.suffix is not None
            and suffix_counts[candidate.suffix] >= max_per_suffix
        ):
            continue

        if (
            max_per_pattern is not None
            and pattern_counts[candidate.pattern] >= max_per_pattern
        ):
            continue

        selected.append(candidate)
        seen_roots.add(candidate.root)
        seen_signatures.add(signature)
        pattern_counts[candidate.pattern] += 1

        if candidate.prefix is not None:
            prefix_counts[candidate.prefix] += 1

        if candidate.suffix is not None:
            suffix_counts[candidate.suffix] += 1

        if len(selected) == count:
            break

    return selected


def generate_codenames(
    count: int = 20,
    *,
    seed: int | None = None,
    candidate_pool_size: int = 1_000,
    max_per_prefix: int = 2,
    max_per_suffix: int = 2,
    corpus: str | None = None,
    parts: CorpusParts | None = None,
) -> list[str]:
    """Generate names from built-in parts, corpus text, or loaded parts."""
    if corpus is not None:
        if parts is not None:
            raise ValueError("Provide either corpus text or learned parts.")
        parts = learn_corpus_parts(corpus)

    rng = random.Random(seed)
    source_words = parts.words if parts is not None else frozenset()
    candidates_by_name: dict[str, Candidate] = {}

    for _ in range(candidate_pool_size):
        if parts is None:
            candidate = generate_candidate(rng)
        else:
            candidate = generate_corpus_candidate(rng, parts)

        if candidate is None or candidate.normalized in source_words:
            continue
        if not is_valid(candidate):
            continue

        current = candidates_by_name.get(candidate.normalized)
        if current is None or candidate.score > current.score:
            candidates_by_name[candidate.normalized] = candidate

    selected = select_diverse(
        list(candidates_by_name.values()),
        count=count,
        max_per_prefix=max_per_prefix,
        max_per_suffix=max_per_suffix,
    )

    return [candidate.name for candidate in selected]

