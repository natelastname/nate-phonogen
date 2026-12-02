# -*- coding: utf-8 -*-
"""
Created on 2026-07-21T23:22:19-04:00

@author: nate
"""
import re

'''
#WORD_RE = re.compile(r"[A-Za-z]+")
WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)

def subtract_words(
    reference_text: str,
    target_text: str,
    *,
    clean: bool = True,
) -> str:
    """
    Remove every word from target_text that occurs in reference_text.

    Matching is case-insensitive. When clean=True, normalize the punctuation
    and whitespace left behind by removed words.
    """
    forbidden = {
        match.group(0).casefold()
        for match in WORD_RE.finditer(reference_text)
    }

    result = WORD_RE.sub(
        lambda match: (
            ""
            if match.group(0).casefold() in forbidden
            else match.group(0)
        ),
        target_text,
    )

    return clean_deleted_text(result) if clean else result


def clean_deleted_text(text: str) -> str:
    """
    Clean punctuation and whitespace left after words have been deleted.
    """
    # Normalize horizontal whitespace without destroying paragraph breaks.
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Remove spaces before closing punctuation.
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)

    # Remove spaces immediately inside brackets.
    text = re.sub(r"([\(\[\{])\s+", r"\1", text)
    text = re.sub(r"\s+([\)\]\}])", r"\1", text)

    # Remove empty bracket and quote pairs.
    previous = None
    while previous != text:
        previous = text
        text = re.sub(r"\(\s*\)|\[\s*\]|\{\s*\}", "", text)
        text = re.sub(r'(["“‘])\s*(["”’])', "", text)

    # Remove commas, semicolons, and colons that have no word on either side.
    text = re.sub(
        r"(?<!\w)\s*[,;:]+\s*(?!\w)",
        " ",
        text,
    )

    # Collapse repeated sentence punctuation.
    text = re.sub(r"\.{2,}", ".", text)
    text = re.sub(r",{2,}", ",", text)
    text = re.sub(r";{2,}", ";", text)
    text = re.sub(r":{2,}", ":", text)
    text = re.sub(r"\?{2,}", "?", text)
    text = re.sub(r"!{2,}", "!", text)

    # Remove punctuation-only stretches between whitespace or boundaries.
    text = re.sub(
        r"(?:(?<=^)|(?<=\s))"
        r"[-—–,.;:!?\"'“”‘’()\[\]{}]+"
        r"(?=\s|$)",
        " ",
        text,
    )

    # Remove leading separators and redundant punctuation combinations.
    text = re.sub(r"^[\s,;:.!?—–-]+", "", text)
    text = re.sub(r"([.!?])\s*[,;:]+", r"\1", text)
    text = re.sub(r"[,;:]\s*([.!?])", r"\1", text)

    # Normalize spaces around em dashes.
    text = re.sub(r"\s*[—–]\s*", " — ", text)

    # Put one space after punctuation when followed directly by a word.
    text = re.sub(r"([,;:!?])(?=\w)", r"\1 ", text)
    text = re.sub(r"\.(?=\w)", ". ", text)

    # Final whitespace cleanup.
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()
'''

WORD_RE = re.compile(
    r"[^\W\d_]+(?:['’][^\W\d_]+)*",
    re.UNICODE,
)

TOKEN_RE = re.compile(
    r"""
    [^\W\d_]+(?:['’][^\W\d_]+)*  # word
    | \.{3}                       # ASCII ellipsis
    | …                           # Unicode ellipsis
    | [.!?]                       # sentence punctuation
    | [,;:]                       # internal punctuation
    | [—–-]                       # dashes
    | ["“”'‘’]                    # quotes
    | [()[\]{}]                   # brackets
    | \S                          # other visible symbol
    """,
    re.VERBOSE | re.UNICODE,
)

def capitalize_after_punctuation(
    text: str,
    *,
    punctuation: str = ".!?",
) -> str:
    """
    Capitalize the first alphabetic character after sentence-ending
    punctuation, without changing the case of any other letters.

    Examples:
        "hello. world!" -> "hello. World!"
        "foo? bar"      -> "foo? Bar"
        "abc\nxyz"      -> "abc\nxyz"   # newline alone does not trigger
    """
    chars = list(text)
    capitalize_next = True  # also capitalize the beginning of the text
    for i, c in enumerate(chars):
        if c.isalpha():
            if capitalize_next:
                chars[i] = c.upper()
                capitalize_next = False
        elif c in punctuation:
            capitalize_next = True
    return "".join(chars)


def clean_deleted_text(
    text: str,
    *,
    preserve_quotes: bool = False,
    preserve_ellipses: bool = False,
    preserve_symbols: bool = True,
) -> str:
    """
    Reconstruct readable text after large numbers of words have been deleted.

    Punctuation that is no longer attached to surviving words is discarded.
    """
    raw_tokens = TOKEN_RE.findall(text)
    tokens: list[str] = []

    for token in raw_tokens:
        if WORD_RE.fullmatch(token):
            tokens.append(token)
            continue

        if token in {".", "!", "?"}:
            # Keep at most one terminal mark after a surviving word.
            if tokens and WORD_RE.fullmatch(tokens[-1]):
                tokens.append(token)
            continue

        if token in {",", ";", ":"}:
            # Keep only when directly following a surviving word. A later
            # normalization pass removes it if no word follows.
            if tokens and WORD_RE.fullmatch(tokens[-1]):
                tokens.append(token)
            continue

        if token in {"...", "…"}:
            if (
                preserve_ellipses
                and tokens
                and WORD_RE.fullmatch(tokens[-1])
            ):
                tokens.append("…")
            continue

        if token in {'"', "“", "”", "'", "‘", "’"}:
            if preserve_quotes:
                tokens.append(token)
            continue

        if token in {"—", "–", "-"}:
            # Keep a dash only between two eventual word regions.
            if tokens and WORD_RE.fullmatch(tokens[-1]):
                tokens.append("—")
            continue

        if token in {"(", ")", "[", "]", "{", "}"}:
            # Brackets usually become meaningless after subtraction.
            continue

        if preserve_symbols and not token.isspace():
            tokens.append(token)

    tokens = _remove_orphaned_punctuation(tokens)
    return capitalize_after_punctuation(_join_clean_tokens(tokens))

def _remove_orphaned_punctuation(tokens: list[str]) -> list[str]:
    """
    Remove commas, dashes, quotes, and symbols that are not supported by words.
    """
    result: list[str] = []

    for index, token in enumerate(tokens):
        previous_is_word = (
            index > 0 and WORD_RE.fullmatch(tokens[index - 1]) is not None
        )
        next_is_word = (
            index + 1 < len(tokens)
            and WORD_RE.fullmatch(tokens[index + 1]) is not None
        )

        if token in {",", ";", ":"}:
            if previous_is_word and next_is_word:
                result.append(token)
            continue

        if token == "—":
            if previous_is_word and next_is_word:
                result.append(token)
            continue

        if token in {".", "!", "?"}:
            if previous_is_word:
                # Replace an existing terminal mark rather than stacking them.
                if result and result[-1] in {".", "!", "?"}:
                    result[-1] = token
                else:
                    result.append(token)
            continue

        if WORD_RE.fullmatch(token):
            result.append(token)
            continue

        # Keep miscellaneous symbols only when adjacent to a word.
        if previous_is_word or next_is_word:
            result.append(token)

    return result


def _join_clean_tokens(tokens: list[str]) -> str:
    parts: list[str] = []
    for token in tokens:
        if WORD_RE.fullmatch(token):
            if parts and not parts[-1].endswith((" ", "— ")):
                parts.append(" ")
            parts.append(token)
            continue
        if token in {".", ",", ";", ":", "!", "?", "…"}:
            while parts and parts[-1] == " ":
                parts.pop()
            parts.append(token)
            parts.append(" ")
            continue
        if token == "—":
            while parts and parts[-1] == " ":
                parts.pop()
            parts.append(" — ")
            continue
        # Symbols and emoji.
        if parts and not parts[-1].endswith(" "):
            parts.append(" ")
        parts.append(token)
        parts.append(" ")

    result = "".join(parts)
    result = re.sub(r"[ \t]+", " ", result)
    result = re.sub(r"\s+([,.;:!?])", r"\1", result)
    result = re.sub(r"([.!?])(?:\s*[.!?])+", r"\1", result)
    result = re.sub(r"\s*—\s*", " — ", result)
    return result.strip()


def remove_duplicate_words(text: str) -> str:
    """
    Remove every occurrence of a word except its first occurrence.

    Matching is case-insensitive while preserving the original spelling and
    capitalization of the first occurrence.

    Example:
        "The cat chased the CAT and the dog."
        -> "The cat chased   and  dog."
    """
    seen: set[str] = set()
    def replace(match: re.Match[str]) -> str:
        word = match.group(0)
        key = word.casefold()
        if key in seen:
            return ""
        seen.add(key)
        return word
    return WORD_RE.sub(replace, text)

def force_grammatical(in_text: str):
    result = remove_duplicate_words(in_text)
    result = clean_deleted_text(result)
    return result

def subtract_words(
    target_text: str,
    reference_text: str,
    *,
    clean: bool = True,
) -> str:
    forbidden = {
        match.group(0).casefold()
        for match in WORD_RE.finditer(reference_text)
    }

    result = WORD_RE.sub(
        lambda match: (
            ""
            if match.group(0).casefold() in forbidden
            else match.group(0)
        ),
        target_text,
    )

    if clean:
        result = clean_deleted_text(
            result,
            preserve_quotes=False,
            preserve_ellipses=False,
        )

    return result



