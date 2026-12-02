import json

import pytest

from nate_phonogen.phono import CorpusParts, generate_codenames, learn_corpus_parts


def test_learned_parts_keep_their_spelling_and_position():
    parts = learn_corpus_parts("Ga\u0301llia Bellum divisa cæsare")

    assert {part.text for part in parts.starts} == {"gál", "bel", "di", "cæ"}
    assert {part.text for part in parts.middles} == {"vi", "sa"}
    assert {part.text for part in parts.ends} == {"lia", "lum", "sa", "re"}


def test_generated_names_recombine_parts_and_exclude_source_words():
    corpus = (
        "Bellatores amaverunt arcam. Veterani vocaverunt legatos. "
        "Matrona ambulavit ad porticum et coronam patriae tulit."
    )
    parts = learn_corpus_parts(corpus)
    starts = [part.text for part in parts.starts]
    ends = [part.text for part in parts.ends]
    middles = [part.text for part in parts.middles] + [""]
    combinations = {
        start + middle + end
        for start in starts
        for middle in middles
        for end in ends
        if len({start, middle, end}) == 3
    }

    names = generate_codenames(corpus=corpus, count=10, seed=42)
    normalized = {name.casefold() for name in names}

    assert len(normalized) == 10
    assert normalized <= combinations
    assert normalized.isdisjoint(parts.words)
    assert names == generate_codenames(corpus=corpus, count=10, seed=42)


def test_unvaried_corpus_yields_no_copies_or_repeated_parts():
    assert generate_codenames(corpus="Gallia GALLIA", seed=42) == []


@pytest.mark.parametrize("corpus", ["", "123!", "brrr", "salt salt"])
def test_corpus_without_enough_parts_is_rejected(corpus):
    with pytest.raises(ValueError, match="two distinct vowel-containing parts"):
        generate_codenames(corpus=corpus)


def test_saved_parts_preserve_seeded_generation():
    corpus = "Gállia Bellum divisa cæsare"
    learned = learn_corpus_parts(corpus)
    saved = learned.to_json()
    loaded = CorpusParts.from_json(saved)

    assert "gál" in saved
    assert loaded == learned
    assert loaded.to_json() == saved
    assert generate_codenames(parts=loaded, seed=42) == generate_codenames(
        corpus=corpus, seed=42
    )


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("version", 2, "Unsupported word parts version"),
        ("starts", [], "nonempty 'starts' array"),
        ("starts", [{"text": "di", "weight": False}], "Invalid part weight"),
        ("ends", [{"text": "sa", "weight": float("inf")}], "Invalid part weight"),
        ("words", [123], "source vocabulary"),
    ],
)
def test_invalid_saved_parts_are_rejected(field, value, message):
    data = json.loads(learn_corpus_parts("Gállia Bellum divisa cæsare").to_json())
    data[field] = value

    with pytest.raises(ValueError, match=message):
        CorpusParts.from_json(json.dumps(data))
