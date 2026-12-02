"""
Constrained bigram randomizer.

Rules:
- Rewrites are always 2 characters -> 2 characters.
- Spaces and punctuation do not participate.
- Every adjacent letter pair created by a rewrite must have appeared in the
  input text or a supplied reference word.
- Replacement text is marked touched and cannot be rewritten again.
- Several mitigation strategies handle source bigrams whose many contexts make
  global replacement difficult. Their relative frequencies are configurable.

Strategies:
    strict
        Replace every untouched occurrence only when one replacement is legal
        in every occurrence context.

    compatible
        Choose a replacement and apply it to every untouched occurrence where
        its left seam, internal pair, and right seam are legal.

    subset
        Choose a replacement and apply it to a random subset of its compatible
        untouched occurrences.

    context
        Narrow the source rule by one observed context, such as l_ab, ab_r, or
        l_ab_r, then replace all compatible untouched occurrences matching that
        context.

Example:
    python bigram_randomizer.py input.txt -o output.txt \
        --seed 42 \
        --rounds 100 \
        --strategy-weights strict=0.15,compatible=0.45,subset=0.20,context=0.20
"""

from __future__ import annotations

import argparse
import random
from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from .util import WORD_RE, force_grammatical, subtract_words

DEFAULT_STRATEGY_WEIGHTS = {
    "strict": 0.0,
    # Instead of requiring all occurrences to work, evaluate each
    # occurrence independently.
    "compatible": 1.0,
    # First perform the compatibility analysis exactly as above.
    # Suppose there are 20 compatible occurrences.
    # Instead of rewriting all 20, randomly choose only some fraction.
    "subset": 0.0,
    "context": 0.20,
}
STRATEGIES = frozenset(DEFAULT_STRATEGY_WEIGHTS)


@dataclass(frozen=True)
class Occurrence:
    start: int
    end: int
    left: str | None
    right: str | None


@dataclass(frozen=True)
class RewriteRecord:
    round_number: int
    strategy: str
    source: str
    replacement: str
    matched_occurrences: int
    applied_occurrences: int
    context: str | None = None


def restore_case(original: str, rewritten: str) -> str:
    if original.isupper():
        return rewritten.upper()
    if original.istitle():
        return rewritten.capitalize()
    return rewritten


def original_bigram_counts(text: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    for match in WORD_RE.finditer(text):
        word = match.group(0).casefold()
        counts.update(word[index : index + 2] for index in range(len(word) - 1))
    return counts


def find_untouched_occurrences(
    text: str,
    touched: Sequence[bool],
    source: str,
) -> list[Occurrence]:
    if len(source) != 2:
        raise ValueError("source must be exactly two characters")

    occurrences: list[Occurrence] = []

    for word_match in WORD_RE.finditer(text):
        word = word_match.group(0).casefold()
        cursor = 0

        while True:
            local_start = word.find(source, cursor)
            if local_start < 0:
                break

            start = word_match.start() + local_start
            end = start + 2

            if not touched[start] and not touched[start + 1]:
                left = word[local_start - 1] if local_start > 0 else None
                right_index = local_start + 2
                right = word[right_index] if right_index < len(word) else None
                occurrences.append(Occurrence(start, end, left, right))

            # Normal left-to-right, non-overlapping matching.
            cursor = local_start + 2

    return occurrences


def occurrence_is_compatible(
    occurrence: Occurrence,
    replacement: str,
    allowed: set[str],
) -> bool:
    if replacement not in allowed:
        return False

    first, second = replacement

    if occurrence.left is not None and occurrence.left + first not in allowed:
        return False
    if occurrence.right is not None and second + occurrence.right not in allowed:
        return False

    return True


def apply_occurrences(
    text: str,
    touched: Sequence[bool],
    occurrences: Sequence[Occurrence],
    replacement: str,
) -> tuple[str, list[bool]]:
    selected = sorted(occurrences, key=lambda occurrence: occurrence.start)
    selected_starts = {occurrence.start for occurrence in selected}

    output_parts: list[str] = []
    output_touched: list[bool] = []
    cursor = 0

    for occurrence in selected:
        if occurrence.start < cursor:
            continue

        output_parts.append(text[cursor : occurrence.start])
        output_touched.extend(touched[cursor : occurrence.start])

        original = text[occurrence.start : occurrence.end]
        rewritten = restore_case(original, replacement)
        output_parts.append(rewritten)
        output_touched.extend([True, True])
        cursor = occurrence.end

    output_parts.append(text[cursor:])
    output_touched.extend(touched[cursor:])

    return "".join(output_parts), output_touched


def weighted_choice(
    rng: random.Random,
    values: Sequence[str],
    weights: Sequence[float],
) -> str:
    if not values:
        raise ValueError("cannot choose from an empty sequence")
    return rng.choices(values, weights=weights, k=1)[0]


def parse_strategy_weights(spec: str) -> dict[str, float]:
    weights = dict(DEFAULT_STRATEGY_WEIGHTS)

    if not spec.strip():
        return weights

    parsed: dict[str, float] = {}
    for item in spec.split(","):
        if "=" not in item:
            raise argparse.ArgumentTypeError(
                f"invalid strategy weight {item!r}; expected name=value"
            )
        name, raw_value = item.split("=", 1)
        name = name.strip()
        if name not in STRATEGIES:
            raise argparse.ArgumentTypeError(
                f"unknown strategy {name!r}; choose from {sorted(STRATEGIES)}"
            )
        try:
            value = float(raw_value)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(
                f"invalid weight for {name!r}: {raw_value!r}"
            ) from exc
        if value < 0:
            raise argparse.ArgumentTypeError("strategy weights cannot be negative")
        parsed[name] = value

    weights.update(parsed)

    if sum(weights.values()) <= 0:
        raise argparse.ArgumentTypeError(
            "at least one strategy weight must be positive"
        )

    return weights


def choose_strategy(
    rng: random.Random,
    strategy_weights: Mapping[str, float],
) -> str:
    names = list(strategy_weights)
    weights = [strategy_weights[name] for name in names]
    return weighted_choice(rng, names, weights)


def choose_source(
    rng: random.Random,
    text: str,
    touched: Sequence[bool],
    source_counts: Counter[str],
    *,
    frequency_exponent: float,
) -> str | None:
    candidates: list[str] = []
    weights: list[float] = []

    for source, original_count in source_counts.items():
        current_count = len(find_untouched_occurrences(text, touched, source))
        if current_count == 0:
            continue

        candidates.append(source)
        weights.append(
            (original_count ** frequency_exponent)
            * (current_count ** 0.35)
        )

    if not candidates:
        return None

    return weighted_choice(rng, candidates, weights)


def choose_replacement(
    rng: random.Random,
    candidates: Sequence[str],
    original_counts: Counter[str],
    *,
    weighting: str,
    source: str,
) -> str:
    if weighting == "uniform":
        weights = [1.0] * len(candidates)
    elif weighting == "frequency":
        weights = [original_counts[candidate] for candidate in candidates]
    elif weighting == "inverse-frequency":
        weights = [
            1.0 / max(original_counts[candidate], 1) ** 0.5
            for candidate in candidates
        ]
    elif weighting == "novelty":
        weights = [
            1.0 + sum(a != b for a, b in zip(source, candidate))
            for candidate in candidates
        ]
    else:
        raise ValueError(f"unknown replacement weighting: {weighting}")

    return weighted_choice(rng, candidates, weights)


def strict_plan(
    rng: random.Random,
    source: str,
    occurrences: Sequence[Occurrence],
    replacements: Sequence[str],
    allowed: set[str],
    original_counts: Counter[str],
    replacement_weighting: str,
) -> tuple[str, list[Occurrence], str | None] | None:
    valid = [
        replacement
        for replacement in replacements
        if all(
            occurrence_is_compatible(occurrence, replacement, allowed)
            for occurrence in occurrences
        )
    ]
    if not valid:
        return None

    replacement = choose_replacement(
        rng,
        valid,
        original_counts,
        weighting=replacement_weighting,
        source=source,
    )
    return replacement, list(occurrences), None


def compatible_plan(
    rng: random.Random,
    source: str,
    occurrences: Sequence[Occurrence],
    replacements: Sequence[str],
    allowed: set[str],
    original_counts: Counter[str],
    replacement_weighting: str,
) -> tuple[str, list[Occurrence], str | None] | None:
    compatible_by_replacement = {
        replacement: [
            occurrence
            for occurrence in occurrences
            if occurrence_is_compatible(occurrence, replacement, allowed)
        ]
        for replacement in replacements
    }
    viable = [
        replacement
        for replacement, matches in compatible_by_replacement.items()
        if matches
    ]
    if not viable:
        return None

    replacement = choose_replacement(
        rng,
        viable,
        original_counts,
        weighting=replacement_weighting,
        source=source,
    )
    return replacement, compatible_by_replacement[replacement], None


def subset_plan(
    rng: random.Random,
    source: str,
    occurrences: Sequence[Occurrence],
    replacements: Sequence[str],
    allowed: set[str],
    original_counts: Counter[str],
    replacement_weighting: str,
    *,
    subset_min_fraction: float,
    subset_max_fraction: float,
) -> tuple[str, list[Occurrence], str | None] | None:
    plan = compatible_plan(
        rng,
        source,
        occurrences,
        replacements,
        allowed,
        original_counts,
        replacement_weighting,
    )
    if plan is None:
        return None

    replacement, compatible, _ = plan
    if not compatible:
        return None

    fraction = rng.uniform(subset_min_fraction, subset_max_fraction)
    count = max(1, round(len(compatible) * fraction))
    count = min(count, len(compatible))
    selected = rng.sample(compatible, count)

    return replacement, selected, f"subset={count}/{len(compatible)}"


def context_plan(
    rng: random.Random,
    source: str,
    occurrences: Sequence[Occurrence],
    replacements: Sequence[str],
    allowed: set[str],
    original_counts: Counter[str],
    replacement_weighting: str,
) -> tuple[str, list[Occurrence], str | None] | None:
    if not occurrences:
        return None

    anchor = rng.choice(list(occurrences))
    context_mode = rng.choice(("left", "right", "both"))

    def matches_context(occurrence: Occurrence) -> bool:
        if context_mode == "left":
            return occurrence.left == anchor.left
        if context_mode == "right":
            return occurrence.right == anchor.right
        return (
            occurrence.left == anchor.left
            and occurrence.right == anchor.right
        )

    narrowed = [
        occurrence
        for occurrence in occurrences
        if matches_context(occurrence)
    ]

    compatible_by_replacement = {
        replacement: [
            occurrence
            for occurrence in narrowed
            if occurrence_is_compatible(occurrence, replacement, allowed)
        ]
        for replacement in replacements
    }
    viable = [
        replacement
        for replacement, matches in compatible_by_replacement.items()
        if matches
    ]
    if not viable:
        return None

    replacement = choose_replacement(
        rng,
        viable,
        original_counts,
        weighting=replacement_weighting,
        source=source,
    )

    left = anchor.left if anchor.left is not None else "^"
    right = anchor.right if anchor.right is not None else "$"

    if context_mode == "left":
        label = f"{left}_{source}"
    elif context_mode == "right":
        label = f"{source}_{right}"
    else:
        label = f"{left}_{source}_{right}"

    return replacement, compatible_by_replacement[replacement], label


def validate_bigram_legality(
    text: str,
    allowed: set[str],
) -> None:
    illegal: set[str] = set()
    for match in WORD_RE.finditer(text):
        word = match.group(0).casefold()
        for index in range(len(word) - 1):
            bigram = word[index : index + 2]
            if bigram not in allowed:
                illegal.add(bigram)

    if illegal:
        raise AssertionError(
            "mutation introduced illegal bigram(s): "
            + ", ".join(sorted(illegal))
        )


def mutate_text(
    text: str,
    *,
    seed: int | None = None,
    rounds: int = 20,
    strategy_weights: Mapping[str, float] | None = None,
    replacement_weighting: str = "uniform",
    frequency_exponent: float = 0.70,
    subset_min_fraction: float = 0.20,
    subset_max_fraction: float = 0.70,
    max_attempts_per_round: int = 20,
    verify: bool = True,
    verbose: bool = False,
    reference_words: Iterable[str] = (),
) -> tuple[str, list[RewriteRecord]]:
    if rounds < 0:
        raise ValueError("rounds cannot be negative")
    if not 0 < subset_min_fraction <= subset_max_fraction <= 1:
        raise ValueError(
            "subset fractions must satisfy 0 < min <= max <= 1"
        )

    rng = random.Random(seed)
    original_counts = original_bigram_counts(text)

    if not original_counts:
        raise ValueError("input does not contain any within-word bigrams")

    replacement_counts = original_counts + original_bigram_counts(
        " ".join(reference_words)
    )
    allowed = set(replacement_counts)
    replacements = list(allowed)
    previous_text = [text]
    current_text = text
    touched: list[bool] = [False] * len(text)
    history: list[RewriteRecord] = []
    weights = dict(strategy_weights or DEFAULT_STRATEGY_WEIGHTS)
    subbed = ""

    for round_index in range(1, rounds + 1):
        record: RewriteRecord | None = None

        for _ in range(max_attempts_per_round):
            strategy = choose_strategy(rng, weights)
            source = choose_source(
                rng,
                current_text,
                touched,
                original_counts,
                frequency_exponent=frequency_exponent,
            )
            if source is None:
                break

            occurrences = find_untouched_occurrences(
                current_text,
                touched,
                source,
            )
            if not occurrences:
                continue

            candidate_replacements = [
                replacement
                for replacement in replacements
                if replacement != source
            ]

            if strategy == "strict":
                plan = strict_plan(
                    rng,
                    source,
                    occurrences,
                    candidate_replacements,
                    allowed,
                    replacement_counts,
                    replacement_weighting,
                )
            elif strategy == "compatible":
                plan = compatible_plan(
                    rng,
                    source,
                    occurrences,
                    candidate_replacements,
                    allowed,
                    replacement_counts,
                    replacement_weighting,
                )
            elif strategy == "subset":
                plan = subset_plan(
                    rng,
                    source,
                    occurrences,
                    candidate_replacements,
                    allowed,
                    replacement_counts,
                    replacement_weighting,
                    subset_min_fraction=subset_min_fraction,
                    subset_max_fraction=subset_max_fraction,
                )
            elif strategy == "context":
                plan = context_plan(
                    rng,
                    source,
                    occurrences,
                    candidate_replacements,
                    allowed,
                    replacement_counts,
                    replacement_weighting,
                )
            else:
                raise AssertionError(f"unhandled strategy: {strategy}")

            if plan is None:
                continue

            replacement, selected_occurrences, context = plan
            if not selected_occurrences:
                continue

            current_text, touched = apply_occurrences(
                current_text,
                touched,
                selected_occurrences,
                replacement,
            )

            if verify:
                validate_bigram_legality(current_text, allowed)

            record = RewriteRecord(
                round_number=round_index,
                strategy=strategy,
                source=source,
                replacement=replacement,
                matched_occurrences=len(occurrences),
                applied_occurrences=len(selected_occurrences),
                context=context,
            )
            history.append(record)

            if verbose:
                context_text = f" context={context}" if context else ""
                print(
                    f"[{round_index:04d}] {strategy:10s} "
                    f"{source!r} -> {replacement!r} "
                    f"applied={len(selected_occurrences)}/"
                    f"{len(occurrences)}{context_text}"
                )
            ##########################################################
            previous_text.append(current_text)
            subbed = subtract_words(
                previous_text[round_index],
                previous_text[round_index-2]
            )
            subbed = force_grammatical(
                subtract_words(previous_text[round_index], previous_text[0])
            )
            print('#################################################')
            print(subbed)
            print('#################################################')
            ##########################################################

            break

        if record is None:
            if verbose:
                print(
                    f"[{round_index:04d}] no valid rewrite found; stopping"
                )
            break

    return subbed, history
    #return current_text, history
